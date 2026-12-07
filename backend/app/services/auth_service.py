"""Auth service: register, authenticate, issue + rotate + revoke sessions."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from backend.app.core.errors import AppError
from backend.app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    generate_reset_token,
    hash_password,
    hash_refresh_token,
    hash_reset_token,
    verify_password,
)
from backend.app.core.settings import get_settings
from backend.app.db.postgres import get_db, is_connected
from backend.app.db.repositories import (
    email_verification_tokens as verify_tokens_repo,
)
from backend.app.db.repositories import password_reset_tokens as reset_tokens_repo
from backend.app.db.repositories import sessions as sessions_repo
from backend.app.db.repositories import users as users_repo
from backend.app.schemas.auth import AuthTokens, UserPublic


logger = logging.getLogger(__name__)


class AuthUnavailableError(AppError):
    code = "auth_unavailable"
    http_status = 503


class EmailExistsError(AppError):
    code = "email_exists"
    http_status = 409


class InvalidCredentialsError(AppError):
    code = "invalid_credentials"
    http_status = 401


class PasswordUnchangedError(AppError):
    code = "password_unchanged"
    http_status = 400


class SessionNotFoundError(AppError):
    code = "session_not_found"
    http_status = 404


def _public(user: dict) -> UserPublic:
    return UserPublic(
        id=str(user["_id"]),
        email=user["email"],
        role=user.get("role", "user"),
        status=user.get("status", "active"),
        is_email_verified=bool(user.get("is_email_verified", False)),
        last_login_at=user.get("last_login_at"),
        created_at=user["created_at"],
    )


def _require_db():
    if not is_connected():
        raise AuthUnavailableError(
            "Authentication requires PostgreSQL. "
            "Set DATABASE_URL in .env and restart."
        )


def _require_db_and_jwt():
    _require_db()
    settings = get_settings()
    if not settings.jwt_enabled:
        raise AuthUnavailableError(
            "JWT secrets are not set. Set JWT_ACCESS_SECRET and "
            "JWT_REFRESH_SECRET in .env (each at least 32 chars) and restart."
        )


async def register(email: str, password: str) -> UserPublic:
    _require_db()
    db = get_db()

    if await users_repo.exists_by_email(db, email):
        raise EmailExistsError("An account with this email already exists.")

    password_hashed = hash_password(password)
    user = await users_repo.create(
        db, email=email, password_hash=password_hashed, role="user"
    )

    # Fire off the first verification token right away. Failures here
    # must not block registration - the user can resend later.
    try:
        await _issue_verification_token(db, user_id=str(user["_id"]), email=email)
    except Exception:
        logger.exception(
            "register: initial verification token could not be issued"
        )

    return _public(user)


async def authenticate(email: str, password: str) -> UserPublic:
    _require_db()
    db = get_db()

    user = await users_repo.find_by_email(db, email)
    if user is None:
        logger.info("login_miss email=%s reason=unknown_email", email)
        raise InvalidCredentialsError("Incorrect email or password.")

    if user.get("status") != "active":
        logger.info("login_miss email=%s reason=not_active", email)
        raise InvalidCredentialsError("Incorrect email or password.")

    if not verify_password(user["password_hash"], password):
        logger.info("login_miss email=%s reason=bad_password", email)
        raise InvalidCredentialsError("Incorrect email or password.")

    # Guide section 5: record the successful login time. Fire-and-forget:
    # do not block the response if the write fails for any reason.
    try:
        await users_repo.touch_last_login(db, str(user["_id"]))
    except Exception:
        logger.exception("touch_last_login failed - login still succeeds")

    return _public(user)


async def issue_session(
    user: UserPublic,
    *,
    user_agent: str | None = None,
    ip: str | None = None,
) -> AuthTokens:
    """Create a new session row and return a fresh access+refresh pair."""
    _require_db_and_jwt()
    settings = get_settings()
    db = get_db()

    expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=settings.REFRESH_TOKEN_TTL_SECONDS
    )
    session_id = await sessions_repo.create_pending(
        db, user_id=user.id, expires_at=expires_at, user_agent=user_agent, ip=ip
    )

    refresh_token, refresh_ttl = create_refresh_token(
        user_id=user.id, session_id=session_id
    )
    access_token, access_ttl = create_access_token(
        user_id=user.id, email=user.email, role=user.role
    )

    await sessions_repo.set_token_hash(
        db, session_id, hash_refresh_token(refresh_token)
    )

    return AuthTokens(
        access_token=access_token,
        access_ttl=access_ttl,
        refresh_token=refresh_token,
        refresh_ttl=refresh_ttl,
        session_id=session_id,
    )


async def rotate_refresh(refresh_token: str) -> tuple[UserPublic, AuthTokens]:
    """Verify the refresh token, revoke the old session, issue a new pair."""
    _require_db_and_jwt()
    db = get_db()

    try:
        payload = decode_refresh_token(refresh_token)
    except Exception:
        raise InvalidCredentialsError("Invalid or expired session.")

    user_id = payload.get("sub")
    session_id = payload.get("sid")
    if not user_id or not session_id:
        raise InvalidCredentialsError("Invalid or expired session.")

    session = await sessions_repo.get_active(
        db, session_id, hash_refresh_token(refresh_token)
    )
    if session is None:
        raise InvalidCredentialsError("Invalid or expired session.")

    # Revoke the old session before issuing a new one.
    await sessions_repo.revoke(db, session_id)

    user_doc = await users_repo.find_by_id(db, user_id)
    if user_doc is None or user_doc.get("status") != "active":
        raise InvalidCredentialsError("Invalid or expired session.")

    user = _public(user_doc)
    tokens = await issue_session(user)
    return user, tokens


async def revoke_session(refresh_token: str) -> None:
    """Called from /logout. Never raises."""
    if not is_connected():
        return
    settings = get_settings()
    if not settings.jwt_enabled:
        return
    db = get_db()
    try:
        payload = decode_refresh_token(refresh_token)
        sid = payload.get("sid")
        if sid:
            await sessions_repo.revoke(db, sid)
    except Exception:
        return


# ---------------------------------------------------------------------------
# Change password + session management (guide section 7 + section 10).
# ---------------------------------------------------------------------------


def _session_id_from_refresh(refresh_token: str | None) -> str | None:
    """Best-effort decode: return the session id carried by the refresh
    token, or None if the token is missing, malformed, or JWT is off.

    Used only to flag the caller's own session in list_user_sessions
    and to preserve it across change_password - never for authorization.
    """
    if not refresh_token:
        return None
    settings = get_settings()
    if not settings.jwt_enabled:
        return None
    try:
        payload = decode_refresh_token(refresh_token)
        sid = payload.get("sid")
        return sid if isinstance(sid, str) else None
    except Exception:
        return None


async def change_password(
    user_id: str,
    current_password: str,
    new_password: str,
    *,
    keep_refresh_token: str | None = None,
) -> int:
    """Verify the current password, store the new hash, and revoke every
    OTHER active session so stolen refresh tokens stop working.

    `keep_refresh_token` is the caller's own refresh cookie; the session
    it names is preserved so the user stays signed in on this device.
    Returns the number of other sessions that were revoked.

    Raises InvalidCredentialsError when the current password is wrong -
    identical to the login error so an attacker cannot tell the two
    apart from a misclicked settings page.
    """
    _require_db()
    db = get_db()

    user_doc = await users_repo.find_by_id(db, user_id)
    if user_doc is None or user_doc.get("status") != "active":
        raise InvalidCredentialsError("Incorrect email or password.")

    if not verify_password(user_doc["password_hash"], current_password):
        logger.info("change_password_miss user=%s reason=bad_current", user_id)
        raise InvalidCredentialsError("Incorrect email or password.")

    if current_password == new_password:
        raise PasswordUnchangedError(
            "New password must differ from the current one."
        )

    new_hash = hash_password(new_password)
    updated = await users_repo.update_password_hash(db, user_id, new_hash)
    if not updated:
        raise InvalidCredentialsError("Incorrect email or password.")

    keep_sid = _session_id_from_refresh(keep_refresh_token)
    if keep_sid:
        revoked = await sessions_repo.revoke_all_except(db, user_id, keep_sid)
    else:
        revoked = await sessions_repo.revoke_all_for_user(db, user_id)

    logger.info(
        "password_changed user=%s revoked_other_sessions=%s", user_id, revoked
    )
    return revoked


async def list_user_sessions(
    user_id: str, *, current_refresh_token: str | None = None
) -> list[dict]:
    """Return active sessions for the user, with a `current` flag on
    the one that matches the caller's refresh cookie."""
    _require_db()
    db = get_db()

    current_sid = _session_id_from_refresh(current_refresh_token)
    rows = await sessions_repo.list_active_for_user(db, user_id)

    out: list[dict] = []
    for row in rows:
        sid = str(row["_id"])
        out.append({
            "id": sid,
            "user_agent": row.get("user_agent"),
            "ip": row.get("ip"),
            "created_at": row["created_at"],
            "expires_at": row["expires_at"],
            "current": sid == current_sid,
        })
    return out


async def revoke_user_session(user_id: str, session_id: str) -> bool:
    """Revoke a session the caller owns. Returns True on success.
    Silently returns False for a session the caller does not own, so
    the endpoint cannot be used to probe for valid session ids."""
    _require_db()
    db = get_db()
    return await sessions_repo.revoke_for_user(db, user_id, session_id)


async def revoke_all_user_sessions(user_id: str) -> int:
    """Log the user out everywhere. Returns the number of sessions
    that were actually revoked by this call."""
    _require_db()
    db = get_db()
    return await sessions_repo.revoke_all_for_user(db, user_id)


# ---------------------------------------------------------------------------
# Forgot / reset password (guide section 6).
# ---------------------------------------------------------------------------


class InvalidResetTokenError(AppError):
    code = "invalid_reset_token"
    http_status = 400


async def request_password_reset(email: str) -> str | None:
    """Create a reset token for the user with this email, if any.

    Returns the RAW token when a reset was issued, or None when no
    active user matches. The route NEVER passes either value back to
    the caller - the client always sees the same generic response, so
    an attacker cannot use the endpoint to enumerate accounts (guide
    section 6). In production the raw token is emailed; here it is
    logged at WARNING level so a developer can grab it from the
    server log.
    """
    _require_db()
    db = get_db()
    settings = get_settings()

    user = await users_repo.find_by_email(db, email)
    if user is None or user.get("status") != "active":
        # Still log at INFO so abuse patterns show up in analytics.
        logger.info("password_reset_miss email=%s", email)
        return None

    # Invalidate any outstanding token so the newest one is the only
    # usable one - prevents replay of an older email.
    await reset_tokens_repo.revoke_all_for_user(db, str(user["_id"]))

    raw = generate_reset_token()
    expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=settings.RESET_TOKEN_TTL_SECONDS
    )
    await reset_tokens_repo.create(
        db,
        user_id=str(user["_id"]),
        token_hash=hash_reset_token(raw),
        expires_at=expires_at,
    )

    # Dev helper: surface the raw token in the server log. Replace this
    # with a real email send before production.
    logger.warning(
        "PASSWORD_RESET_TOKEN email=%s token=%s ttl=%ss",
        email, raw, settings.RESET_TOKEN_TTL_SECONDS,
    )
    return raw


async def reset_password(token: str, new_password: str) -> None:
    """Verify the reset token, update the password hash, mark the token
    used, and revoke every active session so stolen credentials cannot
    continue to work (guide section 6: 'Revoke existing sessions after
    a successful password reset').

    Raises InvalidResetTokenError on any failure - the same code for
    unknown, expired, and already-used tokens, so the client cannot
    tell which case it is.
    """
    _require_db()
    db = get_db()

    row = await reset_tokens_repo.find_active_by_hash(
        db, hash_reset_token(token)
    )
    if row is None:
        raise InvalidResetTokenError(
            "This reset link is invalid or has expired."
        )

    user_id = row["user_id"]
    user_doc = await users_repo.find_by_id(db, user_id)
    if user_doc is None or user_doc.get("status") != "active":
        raise InvalidResetTokenError(
            "This reset link is invalid or has expired."
        )

    # Flip the token first. If this races with another request, only
    # one will win (modified_count==1) and the other will raise.
    flipped = await reset_tokens_repo.mark_used(db, str(row["_id"]))
    if not flipped:
        raise InvalidResetTokenError(
            "This reset link is invalid or has expired."
        )

    await users_repo.update_password_hash(
        db, user_id, hash_password(new_password)
    )
    # Invalidate any other outstanding reset tokens (defense in depth).
    await reset_tokens_repo.revoke_all_for_user(db, user_id)
    # Guide section 6: kick every active session off after a reset.
    revoked = await sessions_repo.revoke_all_for_user(db, user_id)

    logger.info(
        "password_reset_ok user=%s revoked_sessions=%s", user_id, revoked
    )


# ---------------------------------------------------------------------------
# Email verification (guide section 11, Phase 3).
# ---------------------------------------------------------------------------


class InvalidVerificationTokenError(AppError):
    code = "invalid_verification_token"
    http_status = 400


class EmailAlreadyVerifiedError(AppError):
    code = "email_already_verified"
    http_status = 400


async def _issue_verification_token(
    db, *, user_id: str, email: str
) -> str:
    """Create one single-use verification token for this user, invalidate
    older ones, and log the raw token for dev. Returns the raw token so
    tests can read it without parsing the log.
    """
    settings = get_settings()
    await verify_tokens_repo.revoke_all_for_user(db, user_id)

    raw = generate_reset_token()
    expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=settings.VERIFY_EMAIL_TOKEN_TTL_SECONDS
    )
    await verify_tokens_repo.create(
        db,
        user_id=user_id,
        token_hash=hash_reset_token(raw),
        expires_at=expires_at,
    )
    logger.warning(
        "EMAIL_VERIFICATION_TOKEN email=%s token=%s ttl=%ss",
        email, raw, settings.VERIFY_EMAIL_TOKEN_TTL_SECONDS,
    )
    return raw


async def request_email_verification(user_id: str) -> None:
    """Resend a verification link. Safe to call when the user is already
    verified (returns the dedicated 400 so the UI can hide the button)."""
    _require_db()
    db = get_db()

    user = await users_repo.find_by_id(db, user_id)
    if user is None or user.get("status") != "active":
        raise InvalidCredentialsError("Not authenticated.")

    if user.get("is_email_verified"):
        raise EmailAlreadyVerifiedError("This email is already verified.")

    await _issue_verification_token(
        db, user_id=user_id, email=user["email"]
    )


async def verify_email(token: str) -> None:
    """Flip `is_email_verified=True` if the token is valid. A generic
    error is raised for unknown, expired, and already-used tokens.

    A token issued for a user who was verified in the meantime (e.g.
    because they clicked an older link first) is treated as already-used
    for consistency - the UI should fall back to a 'verified' panel."""
    _require_db()
    db = get_db()

    row = await verify_tokens_repo.find_active_by_hash(
        db, hash_reset_token(token)
    )
    if row is None:
        raise InvalidVerificationTokenError(
            "This verification link is invalid or has expired."
        )

    user_id = row["user_id"]
    user_doc = await users_repo.find_by_id(db, user_id)
    if user_doc is None or user_doc.get("status") != "active":
        raise InvalidVerificationTokenError(
            "This verification link is invalid or has expired."
        )

    # Single-use flip first - race-safe via modified_count==1.
    flipped = await verify_tokens_repo.mark_used(db, str(row["_id"]))
    if not flipped:
        raise InvalidVerificationTokenError(
            "This verification link is invalid or has expired."
        )

    await users_repo.mark_email_verified(db, user_id)
    logger.info("email_verified user=%s", user_id)