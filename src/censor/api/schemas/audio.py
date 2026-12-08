from datetime import datetime
from typing import TypedDict
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from sqlmodel import Field
from typing_extensions import NotRequired

from censor.database.enums import AudioStatus


class Word(TypedDict):
    word: str
    start: float
    end: float
    score: float
    flagged: NotRequired[bool]


class AudioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime
    name: str
    duration: int
    credits_used: int
    censored_file_path: str | None
    status: AudioStatus
    user_list: list[str] | None
    use_beep: bool
    sound_effect_id: UUID | None


class CensorOptions(BaseModel):
    user_list: list[str] | None = Field(default=None)
    user_beep: bool = Field(default=False)
    sound_effect_id: UUID | None = Field(default=None)


class SubtitleOptions(BaseModel):
    symbol: str = Field(
        default="*",
        min_length=1,
        description="Symbol to use for censoring words in subtitles",
    )
    visible_characters: int = Field(
        default=1,
        ge=0,
        description="Number of visible characters in the censored word",
    )
