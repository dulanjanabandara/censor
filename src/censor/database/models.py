from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import Column
from sqlalchemy.dialects import postgresql
from sqlmodel import Field, Relationship, SQLModel

from censor.transcription import Word


class AudioStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class User(SQLModel, table=True):
    __tablename__ = "user"  # type: ignore[assignment, misc]

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    name: str
    email: str = Field(index=True, unique=True)
    password_hash: str

    audios: list["Audio"] = Relationship(
        back_populates="user", sa_relationship_kwargs={"lazy": "selectin"}
    )
    sound_effects: list["SoundEffect"] = Relationship(
        back_populates="user", sa_relationship_kwargs={"lazy": "selectin"}
    )


class SoundEffect(SQLModel, table=True):
    __tablename__ = "sound_effect"  # type: ignore[assignment, misc]

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    name: str
    file_path: str

    user_id: UUID = Field(foreign_key="user.id")
    user: User = Relationship(
        back_populates="sound_effects", sa_relationship_kwargs={"lazy": "selectin"}
    )


class Audio(SQLModel, table=True):
    __tablename__ = "audio"  # type: ignore[assignment, misc]

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str
    file_path: str
    censored_file_path: str | None = Field(default=None)
    status: AudioStatus = Field(default=AudioStatus.PENDING)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={"onupdate": datetime.now(timezone.utc)},
    )
    transcription: list[Word] | None = Field(
        default=None, sa_column=Column(postgresql.JSONB)
    )
    use_beep: bool = Field(default=False)
    user_list: list[str] | None = Field(
        default=None, sa_column=Column(postgresql.ARRAY(postgresql.TEXT))
    )

    sound_effect_id: UUID | None = Field(default=None, foreign_key="sound_effect.id")
    sound_effect: SoundEffect = Relationship(
        sa_relationship_kwargs={"lazy": "selectin"}
    )

    user_id: UUID = Field(foreign_key="user.id")
    user: User = Relationship(
        back_populates="audios", sa_relationship_kwargs={"lazy": "selectin"}
    )
