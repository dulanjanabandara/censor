from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from polar.v2026_10 import PolarAsync
from sqlmodel.ext.asyncio.session import AsyncSession

from censor.config import settings
from censor.database.models import User
from censor.database.session import get_session
from censor.service.audio import AudioService
from censor.service.sound_effect import SoundEffectService
from censor.service.user import UserService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/token")

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_audio_service(session: SessionDep) -> AudioService:
    return AudioService(session, UserService(session))


def get_user_service(session: SessionDep) -> UserService:
    return UserService(session)


AudioServiceDep = Annotated[AudioService, Depends(get_audio_service)]


def get_sound_effect_service(session: SessionDep) -> SoundEffectService:
    return SoundEffectService(session)


SoundEffectServiceDep = Annotated[SoundEffectService, Depends(get_sound_effect_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    service: UserServiceDep,
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )

        subject = payload.get("sub")

        if not isinstance(subject, str):
            raise credentials_exception

        user_id = UUID(subject)
    except (jwt.InvalidTokenError, ValueError) as error:
        raise credentials_exception from error

    user = await service.get_user_by_id(user_id)
    if user is None:
        raise credentials_exception

    return user


UserDep = Annotated[User, Depends(get_current_user)]


async def get_polar():
    async with PolarAsync(
        access_token=settings.POLAR_API_TOKEN, environment="sandbox"
    ) as polar:
        yield polar


PolarDep = Annotated[PolarAsync, Depends(get_polar)]
