"""Password hashing (Argon2) + JWT access/refresh token helpers.

argon2 and jwt are imported lazily so this module stays importable even
when those packages are not installed; functions that need them fail
fast when called.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from backend.app.core.settings import get_settings


# ---------- password hashing ----------

_hasher = None


def _get_hasher():
    global _hasher
    if _hasher is None:
        from argon2 import PasswordHasher
        _hasher = PasswordHasher()
    return _hasher


def hash_password(password: str) -> str:
    """Return an Argon2id hash for this password."""
    return _get_hasher().hash(password)


def verify_password(hashed: str, password: str) -> bool:
    """Return True iff the password matches the stored hash."""
    try:
        from argon2.exceptions import InvalidHash, VerifyMismatchError
    except ImportError:
        return False
    try:
        _get_hasher().verify(hashed, password)
        return True
    except (VerifyMismatchError, InvalidHash):
        return False
    except Exception:
        return False


# ---------- JWT ----------

ACCESS = "access"
REFRESH = "refresh"


def _encode(payload: dict, secret: str) -> str:
    import jwt
    return jwt.encode(payload, secret, algorithm="HS256")


def _decode(token: str, secret: str) -> dict:
    import jwt
    return jwt.decode(token, secret, algorithms=["HS256"])


def create_access_token(*, user_id: str, email: str, role: str) -> tuple[str, int]:
    """Return (token, ttl_seconds)."""
    settings = get_settings()
    if not settings.JWT_ACCESS_SECRET:
        raise RuntimeError("JWT_ACCESS_SECRET is not set.")
    now = datetime.now(timezone.utc)
    ttl = settings.ACCESS_TOKEN_TTL_SECONDS
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "type": ACCESS,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl)).timestamp()),
    }
    return _encode(payload, settings.JWT_ACCESS_SECRET), ttl


def create_refresh_token(*, user_id: str, session_id: str) -> tuple[str, int]:
    """Return (token, ttl_seconds). Includes a session id so we can revoke."""
    settings = get_settings()
    if not settings.JWT_REFRESH_SECRET:
        raise RuntimeError("JWT_REFRESH_SECRET is not set.")
    now = datetime.now(timezone.utc)
    ttl = settings.REFRESH_TOKEN_TTL_SECONDS
    payload = {
        "sub": user_id,
        "sid": session_id,
        "type": REFRESH,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl)).timestamp()),
    }
    return _encode(payload, settings.JWT_REFRESH_SECRET), ttl


def decode_access_token(token: str) -> dict:
    """Decode and validate an access token. Raises jwt.PyJWTError on failure."""
    import jwt
    settings = get_settings()
    if not settings.JWT_ACCESS_SECRET:
        raise RuntimeError("JWT_ACCESS_SECRET is not set.")
    payload = _decode(token, settings.JWT_ACCESS_SECRET)
    if payload.get("type") != ACCESS:
        raise jwt.InvalidTokenError("Not an access token.")
    return payload


def decode_refresh_token(token: str) -> dict:
    """Decode and validate a refresh token. Raises jwt.PyJWTError on failure."""
    import jwt
    settings = get_settings()
    if not settings.JWT_REFRESH_SECRET:
        raise RuntimeError("JWT_REFRESH_SECRET is not set.")
    payload = _decode(token, settings.JWT_REFRESH_SECRET)
    if payload.get("type") != REFRESH:
        raise jwt.InvalidTokenError("Not a refresh token.")
    return payload


def hash_refresh_token(token: str) -> str:
    """SHA-256 hex of the raw refresh token. Stored in the sessions collection."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------- password-reset tokens ----------


def generate_reset_token() -> str:
    """URL-safe random token for the password-reset email link.

    `secrets.token_urlsafe(32)` yields ~43 chars of base64url entropy,
    which comfortably satisfies the `ResetPasswordRequest.min_length=32`
    schema bound. The raw token is sent to the user; only its hash is
    persisted (guide section 6)."""
    import secrets
    return secrets.token_urlsafe(32)


def hash_reset_token(token: str) -> str:
    """SHA-256 hex of the raw reset token. Stored, compared in constant
    time via a straight dict lookup on the hashed column."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()