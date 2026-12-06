from uuid import UUID

from celery import chain
from fastapi import HTTPException, UploadFile, status
from sqlmodel.ext.asyncio.session import AsyncSession

from censor.api.schemas import CensorOptions
from censor.database.models import Audio, AudioStatus, SoundEffect, User
from censor.utils import save_file
from censor.worker.audio_censor import AudioCensor
from censor.worker.task import celery_app


class AudioService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.ac = AudioCensor()

    async def get_audio(self, audio_id: UUID) -> Audio | None:
        return await self.session.get(Audio, audio_id)

    async def add_audio(self, file: UploadFile, user: User) -> Audio:
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded audio file must have a filename",
            )

        save_file(file)

        audio = Audio(
            file_path=file.filename.split(".")[0],
            user_id=user.id,
            name=file.filename,
        )
        self.session.add(audio)
        await self.session.commit()
        await self.session.refresh(audio)

        audio_id = str(audio.id)
        chain(
            celery_app.signature(
                "censor.worker.task.transcribe_audio_task",
                args=(audio_id,),
                immutable=True,
            ),
            celery_app.signature(
                "censor.worker.task.detect_profanity_task",
                args=(audio_id,),
                immutable=True,
            ),
            celery_app.signature(
                "censor.worker.task.render_audio_task",
                args=(audio_id,),
                immutable=True,
            ),
        ).apply_async()

        return audio

    async def update_audio(
        self,
        audio_id: UUID,
        user: User,
        options: CensorOptions,
    ) -> Audio:
        audio = await self.get_audio(audio_id)
        if audio is None or audio.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Audio not found",
            )

        if not options.user_beep and options.sound_effect_id is not None:
            sound_effect = await self.session.get(SoundEffect, options.sound_effect_id)
            if sound_effect is None or sound_effect.user_id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Sound effect not found",
                )

        user_list_changed = audio.user_list != options.user_list
        audio.user_list = options.user_list
        audio.use_beep = options.user_beep
        audio.sound_effect_id = options.sound_effect_id
        # audio.status = AudioStatus.PROCESSING
        audio.censored_file_path = None

        self.session.add(audio)
        await self.session.commit()
        await self.session.refresh(audio)

        audio_id_str = str(audio.id)
        task_signatures = []
        if user_list_changed:
            task_signatures.append(
                celery_app.signature(
                    "censor.worker.task.detect_profanity_task",
                    args=(audio_id_str,),
                    immutable=True,
                )
            )
        task_signatures.append(
            celery_app.signature(
                "censor.worker.task.render_audio_task",
                args=(audio_id_str,),
                immutable=True,
            )
        )
        chain(*task_signatures).apply_async()

        return audio
