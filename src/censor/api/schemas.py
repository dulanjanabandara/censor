from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
    email: str
    password: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    email: str


class TokenData(BaseModel):
    access_token: str
    token_type: str

class AudioRead(BaseModel):
    id: UUID
    created_at: datetime
    censored_file_path: str