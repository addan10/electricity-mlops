"""Auth endpoints: register, login (rate-limited), refresh, logout, me."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Request, Response

from backend.app.api.deps import get_current_user
from backend.app.core.rate_limit import login_rate_limit
from backend.app.core.settings import get_settings
from backend.app.schemas.auth import (
    AuthResponse,
    AuthTokens,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    GenericMessageResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionListResponse,
    UserPublic,
    VerifyEmailRequest,
)
from backend.app.services.auth_service import (
    InvalidCredentialsError,
    authenticate,
    change_password,
    issue_session,
    list_user_sessions,
    register,
    request_email_verification,
    request_password_reset,
    reset_password,
    revoke_all_user_sessions,
    revoke_session,
    revoke_user_session,
    rotate_refresh,
    verify_email,
)


router = APIRouter(prefix="/auth", tags=["Auth"])


ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"

ACCESS_PATH = "/"
REFRESH_PATH = "/api/v1/auth"


def _samesite_value(secure: bool) -> str:
    """Pick the SameSite attribute to match the deployment shape.

    Cross-origin fetches with `credentials: include` need SameSite=None,
    which the browser only accepts when Secure=True. For local dev over
    HTTP we stay on Lax so the cookie still rides on same-site navigation.
    """
    return "none" if secure else "lax"


def _set_auth_cookies(response: Response, tokens: AuthTokens) -> None:
    settings = get_settings()
    cookie_kwargs: dict = {
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": _samesite_value(settings.COOKIE_SECURE),
    }
    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN

    response.set_cookie(
        key=ACCESS_COOKIE,
        value=tokens.access_token,
        max_age=tokens.access_ttl,
        path=ACCESS_PATH,
        **cookie_kwargs,
    )
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=tokens.refresh_token,
        max_age=tokens.refresh_ttl,
        path=REFRESH_PATH,
        **cookie_kwargs,
    )


def _clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    kwargs: dict = {
        "samesite": _samesite_value(settings.COOKIE_SECURE),
        "secure": settings.COOKIE_SECURE,
    }
    if settings.COOKIE_DOMAIN:
        kwargs["domain"] = settings.COOKIE_DOMAIN
    response.delete_cookie(ACCESS_COOKIE, path=ACCESS_PATH, **kwargs)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, **kwargs)


@router.post(
    "/register",
    response_model=AuthResponse,
    response_model_by_alias=True,
    status_code=201,
)
async def post_register(payload: RegisterRequest) -> AuthResponse:
    """Create a new user account (role is always 'user')."""
    user = await register(email=payload.email, password=payload.password)
    return AuthResponse(user=user)


@router.post(
    "/login",
    response_model=AuthResponse,
    response_model_by_alias=True,
    dependencies=[Depends(login_rate_limit)],
)
async def post_login(
    payload: LoginRequest,
    request: Request,
    response: Response,
) -> AuthResponse:
    """Verify credentials, set httpOnly auth cookies, AND return the
    access token in the body for non-browser clients.

    Rate limit: 5 attempts per IP per minute.
    """
    user = await authenticate(email=payload.email, password=payload.password)
    tokens = await issue_session(
        user,
        user_agent=request.headers.get("user-agent"),
        ip=request.client.host if request.client else None,
    )
    _set_auth_cookies(response, tokens)
    return AuthResponse(
        user=user,
        access_token=tokens.access_token,
        expires_in=tokens.access_ttl,
    )


@router.post(
    "/refresh",
    response_model=AuthResponse,
    response_model_by_alias=True,
)
async def post_refresh(request: Request, response: Response) -> AuthResponse:
    """Swap a valid refresh cookie for a fresh access + refresh pair."""
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    if not refresh_token:
        raise InvalidCredentialsError("Invalid or expired session.")
    user, tokens = await rotate_refresh(refresh_token)
    _set_auth_cookies(response, tokens)
    return AuthResponse(
        user=user,
        access_token=tokens.access_token,
        expires_in=tokens.access_ttl,
    )


@router.post("/logout")
async def post_logout(request: Request, response: Response) -> dict:
    """Revoke the refresh session (best-effort) and clear cookies."""
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    if refresh_token:
        await revoke_session(refresh_token)
    _clear_auth_cookies(response)
    return {"success": True}


@router.get(
    "/me",
    response_model=UserPublic,
    response_model_by_alias=True,
)
async def get_me(
    current_user: UserPublic = Depends(get_current_user),
) -> UserPublic:
    """Return the currently logged-in user."""
    return current_user


# ---------------------------------------------------------------------------
# Change password + session management (guide section 7 + section 10).
# ---------------------------------------------------------------------------


@router.post("/change-password", response_model=GenericMessageResponse)
async def post_change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: UserPublic = Depends(get_current_user),
) -> GenericMessageResponse:
    """Change the password of the signed-in user.

    - Rejects a wrong `current_password` with the same generic error
      used by /login (guide section 3).
    - Rejects when the new password equals the old one.
    - Revokes every OTHER active session; the caller stays signed in
      on this device (guide section 7).
    """
    revoked = await change_password(
        user_id=current_user.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        keep_refresh_token=request.cookies.get(REFRESH_COOKIE),
    )
    return GenericMessageResponse(
        message=f"Password updated. {revoked} other session(s) revoked."
    )


@router.get("/sessions", response_model=SessionListResponse)
async def get_sessions(
    request: Request,
    current_user: UserPublic = Depends(get_current_user),
) -> SessionListResponse:
    """List the user's active sessions, with `current=true` on the one
    this request is coming from (guide section 10)."""
    items = await list_user_sessions(
        user_id=current_user.id,
        current_refresh_token=request.cookies.get(REFRESH_COOKIE),
    )
    return SessionListResponse(count=len(items), items=items)


@router.delete("/sessions/{session_id}", response_model=GenericMessageResponse)
async def delete_session(
    session_id: str = Path(..., description="Session id (Mongo _id as hex)."),
    current_user: UserPublic = Depends(get_current_user),
) -> GenericMessageResponse:
    """Revoke one session the caller owns. The response is the same
    whether the id was not found or belonged to a different user, so
    this endpoint cannot be used to probe for valid session ids."""
    await revoke_user_session(
        user_id=current_user.id, session_id=session_id
    )
    return GenericMessageResponse(message="Session revoked.")


@router.post("/logout-all", response_model=GenericMessageResponse)
async def post_logout_all(
    response: Response,
    current_user: UserPublic = Depends(get_current_user),
) -> GenericMessageResponse:
    """Revoke every active session for the user and clear local cookies.
    Useful after a suspected compromise (guide section 7)."""
    revoked = await revoke_all_user_sessions(user_id=current_user.id)
    _clear_auth_cookies(response)
    return GenericMessageResponse(
        message=f"Signed out of {revoked} session(s)."
    )


# ---------------------------------------------------------------------------
# Forgot / reset password (guide section 6).
# ---------------------------------------------------------------------------


# Shared across the hit and the miss so the response is byte-identical
# whether or not the email exists - no account enumeration.
_RESET_GENERIC_MESSAGE = (
    "If an account exists for that email, a reset link has been sent."
)


@router.post(
    "/forgot-password",
    response_model=GenericMessageResponse,
    dependencies=[Depends(login_rate_limit)],
)
async def post_forgot_password(
    payload: ForgotPasswordRequest,
) -> GenericMessageResponse:
    """Start a password reset. The response is always generic; the raw
    token is NEVER returned over HTTP - it is emailed in production and
    logged to the server console in development (guide section 6).

    Shares the /login rate limit so this endpoint cannot be used as an
    account-enumeration oracle via timing or response-count signals.
    """
    await request_password_reset(email=payload.email)
    return GenericMessageResponse(message=_RESET_GENERIC_MESSAGE)


@router.post(
    "/reset-password",
    response_model=GenericMessageResponse,
    dependencies=[Depends(login_rate_limit)],
)
async def post_reset_password(
    payload: ResetPasswordRequest,
) -> GenericMessageResponse:
    """Finish a password reset. On success every active session for
    the user is revoked (guide section 6); the client must log in again.
    A generic error is returned for unknown, expired and already-used
    tokens alike."""
    await reset_password(
        token=payload.token, new_password=payload.new_password
    )
    return GenericMessageResponse(
        message="Password updated. Please log in again."
    )


# ---------------------------------------------------------------------------
# Email verification (guide section 11, Phase 3).
# ---------------------------------------------------------------------------


@router.post(
    "/send-verification",
    response_model=GenericMessageResponse,
    dependencies=[Depends(login_rate_limit)],
)
async def post_send_verification(
    current_user: UserPublic = Depends(get_current_user),
) -> GenericMessageResponse:
    """Request a fresh verification email. Only the logged-in user can
    ask for their own link, so this endpoint cannot be abused to
    enumerate accounts. Rate-limited to blunt spam campaigns."""
    await request_email_verification(user_id=current_user.id)
    return GenericMessageResponse(
        message="Verification email sent. Check your inbox."
    )


@router.post(
    "/verify-email",
    response_model=GenericMessageResponse,
    dependencies=[Depends(login_rate_limit)],
)
async def post_verify_email(
    payload: VerifyEmailRequest,
) -> GenericMessageResponse:
    """Verify an email with the single-use token sent to it. A generic
    error is returned for unknown, expired and already-used tokens."""
    await verify_email(token=payload.token)
    return GenericMessageResponse(message="Email verified.")