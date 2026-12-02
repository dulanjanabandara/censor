from typing import Annotated

from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from censor.database.session import get_session
from censor.service.audio import AudioService


def get_audio_service(
    session: AsyncSession = Depends(get_session),  # noqa: B008
) -> AudioService:
    return AudioService(session) 


AudioServiceDep = Annotated[AudioService, Depends(get_audio_service)]
