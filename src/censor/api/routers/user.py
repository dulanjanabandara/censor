from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from polar.v2026_10.webhooks import PolarWebhookError, validate_event

from censor.api.dependencies import PolarDep, UserDep, UserServiceDep
from censor.api.schemas.user import (
    CheckoutSessionCreate,
    TokenData,
    UserCreate,
    UserRead,
)
from censor.config import settings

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


@router.get("/me", response_model=UserRead)
async def read_user(user: UserDep):
    return user


@router.post("/user/checkout")
async def create_checkout(body: CheckoutSessionCreate, user: UserDep, polar: PolarDep):
    try:
        checkout = await polar.checkouts.create(
            products=[settings.POLAR_PRODUCT_ID],
            customer_email=user.email,
            external_customer_id=str(user.id),
            prices={
                settings.POLAR_PRODUCT_ID: [
                    {"amount_type": "fixed", "price_amount": int(body.amount * 100)}
                ]
            },
        )

        return {"url": checkout.url}
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="failed to create checkout session",
        )


@router.post("/webhooks/polar", include_in_schema=False)
async def handle_polar_webhook(request: Request, service: UserServiceDep):
    try:
        event = validate_event(
            body=await request.body(),
            headers=dict(request.headers),
            secret=settings.POLAR_WEBHOOK_SECRET,
        )

        if event.type == "order.created":
            user_id = UUID(event.data.customer.external_id)
            await service.add_credits(user_id, event.data.subtotal_amount)
    except PolarWebhookError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="invalid Polar webhook"
        ) from error
