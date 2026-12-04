from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from sqlmodel.ext.asyncio.session import AsyncSession

from censor.audio_censor import AudioCensor
from censor.database.models import Audio, User
from censor.utils import get_file_path, save_file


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

        filename = file.filename
        file_path = save_file(file)
        output_path = get_file_path(f"censored_{filename}")

        audio = Audio(
            file_path=file.filename,
            censored_file_path=f"censored_{file.filename}",
            user_id=user.id
        )
        self.session.add(audio)
        await self.session.commit()
        await self.session.refresh(audio)

        words = self.ac.transcribe_audio(file_path)
        self.ac.mute_audio(
            input_path=file_path,
            output_path=output_path,
            word_segments=self.ac.detect_profanity(words),
        )

        return audio