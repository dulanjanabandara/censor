from uuid import UUID

import jwt
from fastapi import HTTPException, status
from passlib.context import CryptContext
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession
from starlette.concurrency import run_in_threadpool

from censor.config import settings
from censor.database.models import User

password_context = CryptContext(schemes=["argon2"], deprecated="auto")


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_user_by_id(self, user_id: UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def add_user(self, name: str, email: str, password: str) -> User:
        # existing_user = await self.session.exec(
        #     select(User).where(User.email == email),
        # )
        # if existing_user.first() is not None:
        #     raise ValueError("A user with this email already exists")

        user = User(
            name=name,
            email=email,
            password_hash=await run_in_threadpool(password_context.hash, password),
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def generate_token(self, email: str, password: str) -> str | None:
        user = await self.session.scalar(
            select(User).where(User.email == email),
        )

        if user is None:
            return None

        valid_password = await run_in_threadpool(
            password_context.verify,
            password,
            user.password_hash,
        )

        if not valid_password:
            return None

        return jwt.encode(
            {"sub": str(user.id)},
            settings.JWT_SECRET,
            algorithm=settings.JWT_ALGORITHM,
        )

    async def deduct_credits(self, user: User, amount: int) -> None:
        if user.credits < amount:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="insufficient credits",
            )
        user.credits -= amount
        self.session.add(user)
        await self.session.commit()

    async def add_credits(self, user_id: UUID, amount: int):
        user = await self.get_user_by_id(user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="user not found"
            )

        user.credits += amount
        self.session.add(user)
        await self.session.commit()
