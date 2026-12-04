from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlmodel import Field, SQLModel


class User(SQLModel, table=True):
    __tablename__ = "user"  # type: ignore[assignment, misc]

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    email: str = Field(index=True, unique=True)
    password_hash: str


class Audio(SQLModel, table=True):
  __tablename__ = "audio"  # type: ignore[assignment, misc]
  
  id: UUID = Field(default_factory=uuid4, primary_key=True)
  created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
  file_path: str
  censored_file_path: str
  
  