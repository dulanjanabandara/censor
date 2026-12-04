from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from sqlmodel import Field, Relationship, SQLModel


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


class Audio(SQLModel, table=True):
    __tablename__ = "audio"  # type: ignore[assignment, misc]

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    file_path: str
    censored_file_path: str | None = Field(default=None)
    status: AudioStatus = Field(default=AudioStatus.PENDING)

    user_id: UUID = Field(foreign_key="user.id")

    user: User = Relationship(
        back_populates="audios", sa_relationship_kwargs={"lazy": "selectin"}
    )
