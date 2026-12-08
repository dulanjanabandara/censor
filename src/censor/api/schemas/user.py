from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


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
    credits: int


class TokenData(BaseModel):
    access_token: str
    token_type: str


class CheckoutSessionCreate(BaseModel):
    amount: Decimal = Field(default=Decimal("0.5"), ge=Decimal("0.5"), decimal_places=2)
