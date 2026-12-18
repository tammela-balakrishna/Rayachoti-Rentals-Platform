"""Authentication routes: signup, password login, OTP flow, refresh, and profile."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.schemas.user import (
    OTPDispatchResponse,
    OTPRequest,
    OTPVerifyRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserLoginRequest,
    UserPublicResponse,
    UserSignupRequest,
)
from app.services import auth_service
from app.services.auth_rate_limit import rate_limit
from app.config import settings
from app.utils.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/signup",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a tenant or landlord account",
)
async def signup(
    payload: UserSignupRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    return await auth_service.register_user(payload, db)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate with phone number and password",
)
async def login(
    payload: UserLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    if settings.ALLOW_LEGACY_AUTH:
        await rate_limit(db, "legacy-login", payload.phone, 12)
    return await auth_service.authenticate_with_password(payload, db)


@router.post(
    "/otp/request",
    response_model=OTPDispatchResponse,
    summary="Request an SMS/WhatsApp OTP code",
)
async def otp_request(payload: OTPRequest) -> OTPDispatchResponse:
    return await auth_service.request_otp(payload.phone)


@router.post(
    "/otp/verify",
    response_model=TokenResponse,
    summary="Verify OTP and issue JWT access/refresh tokens",
)
async def otp_verify(
    payload: OTPVerifyRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    return await auth_service.verify_otp_and_login(payload, db)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Exchange refresh token for a fresh access token",
)
async def refresh_token(
    payload: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    return await auth_service.refresh_user_tokens(payload.refresh_token, db)


@router.get(
    "/me",
    response_model=UserPublicResponse,
    summary="Fetch authenticated user profile",
)
async def get_me(current_user: User = Depends(get_current_user)) -> UserPublicResponse:
    return UserPublicResponse.model_validate(current_user)


# These endpoints authenticate the Supabase identity before an application
# profile exists; they deliberately do not use get_current_user.
from app.schemas.user import SupabaseOnboardingRequest, SupabaseLinkRequest
from app.services.supabase_onboarding import onboard_tenant, link_tenant
from app.utils.deps import bearer_scheme
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials


@router.post("/supabase/onboard", response_model=UserPublicResponse, status_code=201)
async def supabase_onboard(
    payload: SupabaseOnboardingRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(401, "Supabase access token required.")
    return await onboard_tenant(credentials.credentials, payload, db)


@router.post("/supabase/link", response_model=UserPublicResponse)
async def supabase_link(
    payload: SupabaseLinkRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(401, "Supabase access token required.")
    return await link_tenant(credentials.credentials, payload, db)
