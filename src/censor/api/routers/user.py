from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from censor.api.dependencies import UserDep, UserServiceDep
from censor.api.schemas.user import TokenData, UserCreate, UserRead

router = APIRouter(tags=["user"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
async def register_user(
    user: UserCreate,
    service: UserServiceDep,
) -> UserRead:
    created_user = await service.add_user(user.name, user.email, user.password)
    return UserRead.model_validate(created_user)


@router.post("/token", response_model=TokenData)
async def login_user(
    credentials: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: UserServiceDep,
):
    access_token = await service.generate_token(
        email=credentials.username,
        password=credentials.password,
    )
    if access_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {"access_token": access_token, "token_type": "bearer"}
