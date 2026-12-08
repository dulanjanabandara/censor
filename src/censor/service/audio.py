from random import choice
from uuid import UUID

from celery import chain
from fastapi import HTTPException, UploadFile, status
from pydub import AudioSegment
from sqlmodel.ext.asyncio.session import AsyncSession

from censor.api.schemas.audio import CensorOptions, SubtitleOptions
from censor.database.models import Audio, AudioStatus, SoundEffect, User
from censor.object_storage import storage

# from censor.utils import save_file
from censor.service.user import UserService
from censor.worker.audio_censor import AudioCensor
from censor.worker.task import celery_app


class AudioService:
    def __init__(self, session: AsyncSession, user_service: UserService):
        self.session = session
        self.ac = AudioCensor()
        self.user_service = user_service

    async def get_audio(self, audio_id: UUID) -> Audio | None:
        return await self.session.get(Audio, audio_id)

    async def download_subtitle(
        self, audio_id: UUID, user: User, options: SubtitleOptions
    ) -> str:
        audio = await self.get_audio(audio_id)
        if audio is None or audio.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Audio not found",
            )
        if audio.transcription is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Audio transcription is not ready",
            )

        subtitle_entries = []
        for index, segment in enumerate(audio.transcription, start=1):
            text = segment["word"].strip()
            if segment.get("flagged", False):
                visible_characters = min(options.visible_characters, len(text))
                masked_characters = len(text) - visible_characters
                mask = "".join(choice(options.symbol) for _ in range(masked_characters))
                text = text[:visible_characters] + mask

            start = self._format_subtitle_timestamp(segment["start"])
            end = self._format_subtitle_timestamp(segment["end"])
            subtitle_entries.append(f"{index}\n{start} --> {end}\n{text}")

        return "\n\n".join(subtitle_entries) + ("\n" if subtitle_entries else "")

    @staticmethod
    def _format_subtitle_timestamp(seconds: float) -> str:
        milliseconds = max(0, round(seconds * 1000))
        hours, remainder = divmod(milliseconds, 3_600_000)
        minutes, remainder = divmod(remainder, 60_000)
        whole_seconds, milliseconds = divmod(remainder, 1000)
        return f"{hours:02}:{minutes:02}:{whole_seconds:02},{milliseconds:03}"

    async def add_audio(
        self, file: UploadFile, user: User, options: CensorOptions
    ) -> Audio:
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded audio file must have a filename",
            )

        duration = round(AudioSegment.from_file(file.file).duration_seconds)

        required_credits = duration * 3
        await self.user_service.deduct_credits(user, required_credits)

        # save_file(file)
        storage.upload_file(
            file.file, key=file.filename, content_type=file.content_type
        )

        audio = Audio(  # pyright: ignore[reportGeneralTypeIssues]
            file_path=file.filename,
            duration=duration,
            credits_reserved=required_credits,
            user_id=user.id,
            name=file.filename,
            user_list=options.user_list,
            use_beep=options.user_beep,
            sound_effect_id=options.sound_effect_id,
        )
        self.session.add(audio)
        await self.session.commit()
        await self.session.refresh(audio)

        audio_id = str(audio.id)  # pyright: ignore[reportGeneralTypeIssues]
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
        required_credits = audio.duration * (2 if user_list_changed else 1)
        await self.user_service.deduct_credits(user, required_credits)
        audio.credits_reserved += required_credits

        audio.user_list = options.user_list
        audio.use_beep = options.user_beep
        audio.sound_effect_id = options.sound_effect_id
        audio.status = AudioStatus.PROCESSING
        audio.censored_file_path = None

        self.session.add(audio)
        await self.session.commit()
        await self.session.refresh(audio)

        audio_id_str = str(audio.id)
        task_signatures = [
            celery_app.signature(
                "censor.worker.task.detect_profanity_task",
                args=(audio_id_str,),
                immutable=True,
            )
        ]
        task_signatures.append(
            celery_app.signature(
                "censor.worker.task.render_audio_task",
                args=(audio_id_str,),
                immutable=True,
            )
        )
        chain(*task_signatures).apply_async()

        return audio
