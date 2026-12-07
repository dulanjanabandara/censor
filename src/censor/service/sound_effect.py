from fastapi import HTTPException, UploadFile, status
from sqlmodel.ext.asyncio.session import AsyncSession

from censor.database.models import SoundEffect, User
from censor.object_storage import storage

# from censor.utils import save_file


class SoundEffectService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add_sound_effect(self, file: UploadFile, user: User) -> SoundEffect:
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded sound effect must have a filename",
            )

        # save_file(file)
        storage.upload_file(
            file.file, key=file.filename, content_type=file.content_type
        )

        sound_effect = SoundEffect(
            name=file.filename,
            file_path=file.filename,
            user_id=user.id,
        )
        self.session.add(sound_effect)
        await self.session.commit()
        await self.session.refresh(sound_effect)
        return sound_effect
