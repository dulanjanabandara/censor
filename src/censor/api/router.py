from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, status
from fastapi.security import OAuth2PasswordRequestForm

from censor.api.dependencies import (
    AudioServiceDep,
    SoundEffectServiceDep,
    UserDep,
    UserServiceDep,
)
from censor.api.schemas import (
    AudioRead,
    SoundEffectRead,
    TokenData,
    UserCreate,
    UserRead,
    CensorOptions,
)

router = APIRouter()


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
async def register_user(
    user: UserCreate,
    service: UserServiceDep,
) -> UserRead:
    created_user = await service.add_user(user.name, user.email, user.password)
    return UserRead.model_validate(created_user)


@router.post("/token", response_model=TokenData)
async def login_user(
    credentials: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: UserServiceDep,
):
    access_token = await service.generate_token(
        email=credentials.username,
        password=credentials.password,
    )
    if access_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/audio", response_model=list[AudioRead])
async def read_all_audios(service: AudioServiceDep, user: UserDep):
    return user.audios


@router.get("/audio/{audio_id}", response_model=AudioRead)
async def read_audio(audio_id: UUID, service: AudioServiceDep, user: UserDep):
    audio = await service.get_audio(audio_id)

    if not audio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Audio not found"
        )

    return audio


@router.post("/audio", response_model=AudioRead)
async def submit_audio(
    request: Request, audio_file: UploadFile, service: AudioServiceDep, user: UserDep
):
    audio = await service.add_audio(audio_file, user)
    # audio, filename = AudioService(session).add_audio(audio_file)

    # return {
    #     "message": f"Received audio file: {filename}",
    #     "data": {
    #         "id": audio.id,
    #         "url": str(
    #             request.url_for(
    #                 "uploads",
    #                 path=f"censored_{filename}",
    #             )
    #         ),
    #     },
    # }
    return audio


@router.patch("/audio/{audio_id}", response_model=AudioRead)
async def update_audio(
    audio_id: UUID,
    options: CensorOptions,
    service: AudioServiceDep,
    user: UserDep,
) -> AudioRead:
    audio = await service.update_audio(
        audio_id,
        user,
        options,
    )
    return AudioRead.model_validate(audio)


@router.post(
    "/sfx",
    response_model=SoundEffectRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_sound_effect(
    file: UploadFile,
    service: SoundEffectServiceDep,
    user: UserDep,
) -> SoundEffectRead:
    sound_effect = await service.add_sound_effect(file, user)
    return SoundEffectRead.model_validate(sound_effect)


@router.get("/sfx", response_model=list[SoundEffectRead])
def read_all_sound_effects(user: UserDep) -> list[SoundEffectRead]:
    return [
        SoundEffectRead.model_validate(sound_effect)
        for sound_effect in user.sound_effects
    ]
