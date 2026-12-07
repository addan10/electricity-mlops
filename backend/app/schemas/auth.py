"""Auth request/response models.

Applies the Production-Grade Login Module guide via Pydantic:

- `extra="forbid"` on every model: unexpected keys are rejected.
- Emails are normalized (trim + lowercase) at the schema layer so the
  repository and the database see one canonical form.
- Passwords have a minimum length AND a minimum character-class check.
- `UserPublic` never carries `password_hash`, refresh tokens or any
  other secret; it is the only user shape returned over HTTP.
- Request models exist for every endpoint in the guide's section 10
  (login, register, refresh, logout, forgot/reset password, change
  password, list/revoke sessions, logout-all).
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128
EMAIL_MAX_LENGTH = 254  # RFC 5321

RESET_TOKEN_MIN_LENGTH = 32
RESET_TOKEN_MAX_LENGTH = 256


# Shared Pydantic config for every auth model. The whole project is
# snake_case on the wire (region.py, forecast.py, etc.), so auth sticks
# to that for consistency with the existing frontend contract.
_CFG = ConfigDict(extra="forbid")


def _normalize_email(v: str) -> str:
    """Trim + lowercase. Called from every model that accepts an email
    so the DB only ever sees one canonical form (guide section 5)."""
    return v.strip().lower()


def _check_password_strength(v: str) -> str:
    """At least one letter AND at least one digit. The length bound is
    enforced by the Field itself; this only checks character classes."""
    if not re.search(r"[A-Za-z]", v):
        raise ValueError("Password must contain at least one letter.")
    if not re.search(r"\d", v):
        raise ValueError("Password must contain at least one digit.")
    return v


# ---------------------------------------------------------------------------
# Register / login
# ---------------------------------------------------------------------------


class RegisterRequest(BaseModel):
    """POST /auth/register.

    Password rules:
      - 10-128 characters
      - at least one letter AND at least one digit
    """

    model_config = _CFG

    email: EmailStr = Field(max_length=EMAIL_MAX_LENGTH)
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize(cls, v: str) -> str:
        return _normalize_email(v)

    @field_validator("password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        return _check_password_strength(v)


class LoginRequest(BaseModel):
    """POST /auth/login.

    No strength check here on purpose: legacy accounts may hold weaker
    passwords and must still be able to log in. The caller only needs
    the string to be non-empty and bounded (to blunt DoS payloads).
    """

    model_config = _CFG

    email: EmailStr = Field(max_length=EMAIL_MAX_LENGTH)
    password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH * 2)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize(cls, v: str) -> str:
        return _normalize_email(v)


# ---------------------------------------------------------------------------
# Forgot / reset / change password
# ---------------------------------------------------------------------------


class ForgotPasswordRequest(BaseModel):
    """POST /auth/forgot-password.

    The response for this endpoint is always generic (guide section 6):
    whether or not the email exists, the client sees the same message.
    """

    model_config = _CFG

    email: EmailStr = Field(max_length=EMAIL_MAX_LENGTH)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize(cls, v: str) -> str:
        return _normalize_email(v)


class ResetPasswordRequest(BaseModel):
    """POST /auth/reset-password.

    `token` is the raw reset token delivered by email; the server
    stores only its hash and compares in constant time.
    """

    model_config = _CFG

    token: str = Field(
        min_length=RESET_TOKEN_MIN_LENGTH, max_length=RESET_TOKEN_MAX_LENGTH
    )
    new_password: str = Field(
        min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH
    )

    @field_validator("new_password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        return _check_password_strength(v)


class VerifyEmailRequest(BaseModel):
    """POST /auth/verify-email.

    `token` is the raw verification token delivered by email. The same
    min/max length rules as reset tokens apply - they come from the
    same generator.
    """

    model_config = _CFG

    token: str = Field(
        min_length=RESET_TOKEN_MIN_LENGTH, max_length=RESET_TOKEN_MAX_LENGTH
    )


class ChangePasswordRequest(BaseModel):
    """POST /auth/change-password (authenticated).

    The user must prove they know the current password before the new
    one is accepted; this is distinct from the token-based reset flow.
    """

    model_config = _CFG

    current_password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH * 2)
    new_password: str = Field(
        min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH
    )

    @field_validator("new_password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        return _check_password_strength(v)


# ---------------------------------------------------------------------------
# Public user shape
# ---------------------------------------------------------------------------


class UserPublic(BaseModel):
    """The only user shape returned over HTTP.

    It must NEVER carry `password_hash`, refresh tokens or any other
    secret - that is the central promise of the guide's section 2.
    """

    model_config = _CFG

    id: str
    email: EmailStr
    role: Literal["user", "admin"]
    status: Literal["active", "inactive", "suspended"]
    is_email_verified: bool = False
    last_login_at: datetime | None = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Session / token shapes
# ---------------------------------------------------------------------------


class SessionPublic(BaseModel):
    """GET /auth/sessions item.

    Only non-sensitive metadata; never the refresh token or its hash.
    """

    model_config = _CFG

    id: str
    user_agent: str | None = None
    ip: str | None = None
    created_at: datetime
    expires_at: datetime
    current: bool = False


class SessionListResponse(BaseModel):
    """GET /auth/sessions response."""

    model_config = _CFG

    success: bool = True
    count: int
    items: list[SessionPublic]


# ---------------------------------------------------------------------------
# API response envelopes
# ---------------------------------------------------------------------------


class AuthResponse(BaseModel):
    """Response for /auth/register, /auth/login, /auth/refresh, /auth/me.

    The access token is ALSO returned in the body (not just as a cookie)
    so non-browser clients (mobile, CLI, server-to-server) can read it.
    The refresh token stays cookie-only; it must not appear in bodies.
    """

    model_config = _CFG

    success: bool = True
    user: UserPublic
    access_token: str | None = None
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int | None = Field(
        default=None, description="Access-token TTL in seconds."
    )


class GenericMessageResponse(BaseModel):
    """Used by /auth/forgot-password, /auth/logout, /auth/logout-all and
    any other endpoint that returns a generic status (guide section 3:
    'Return a generic authentication failure for invalid credentials')."""

    model_config = _CFG

    success: bool = True
    message: str = "OK"


# ---------------------------------------------------------------------------
# Internal (service-layer) shapes - never leave the server as-is
# ---------------------------------------------------------------------------


class AuthTokens(BaseModel):
    """Internal: tokens + TTLs. Never returned in HTTP responses - they
    are set as httpOnly cookies instead (guide section 4)."""

    model_config = _CFG

    access_token: str
    access_ttl: int
    refresh_token: str
    refresh_ttl: int
    session_id: str
