from fastapi import APIRouter, UploadFile, status

from censor.api.dependencies import SoundEffectServiceDep, UserDep
from censor.api.schemas.sound_effect import SoundEffectRead

router = APIRouter(prefix="/sfx", tags=["sound effects"])


@router.post(
    "/",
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


@router.get("/", response_model=list[SoundEffectRead])
def read_all_sound_effects(user: UserDep) -> list[SoundEffectRead]:
    return [
        SoundEffectRead.model_validate(sound_effect)
        for sound_effect in user.sound_effects
    ]
