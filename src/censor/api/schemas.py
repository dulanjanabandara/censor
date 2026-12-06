from sqlmodel import Field
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from censor.database.models import AudioStatus


class UserCreate(BaseModel):
    name: str
    email: str
    password: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    name: str
    email: str


class TokenData(BaseModel):
    access_token: str
    token_type: str


class AudioRead(BaseModel):
    id: UUID
    created_at: datetime
    censored_file_path: str | None
    status: AudioStatus
    user_list: list[str] | None
    use_beep: bool
    sound_effect_id: UUID | None


class CensorOptions(BaseModel):
    user_list: list[str] | None = Field(default=None)
    user_beep: bool = Field(default=False)
    sound_effect_id: UUID | None = Field(default=None)


class SoundEffectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    name: str
