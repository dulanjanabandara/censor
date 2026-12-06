from fastapi import APIRouter

from censor.api.routers.audio import router as audio_router
from censor.api.routers.sound_effect import router as sound_effect_router
from censor.api.routers.user import router as user_router

master_router = APIRouter()

master_router.include_router(user_router)
master_router.include_router(audio_router)
master_router.include_router(sound_effect_router)
