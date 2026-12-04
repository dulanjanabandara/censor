from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from sqlmodel.ext.asyncio.session import AsyncSession

from censor.database.models import Audio, User
from censor.utils import save_file
from censor.worker.audio_censor import AudioCensor
from censor.worker.task import censor_audio_task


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
            file_path=file.filename,
            user_id=user.id,
        )
        self.session.add(audio)
        await self.session.commit()
        await self.session.refresh(audio)

        censor_audio_task.delay(str(audio.id))  # type: ignore

        return audio
