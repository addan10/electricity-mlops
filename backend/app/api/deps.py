"""Shared FastAPI dependencies.

Model / device:
    get_model, get_device

Auth:
    get_current_user     -> UserPublic (401 if no/invalid cookie or no DB)
    require_role("admin") -> UserPublic (403 if wrong role)
    AuthForbiddenError    -> 403 envelope
"""

from __future__ import annotations

from typing import Callable

from fastapi import Depends, Request

from backend.app.core.errors import AppError
from backend.app.db.postgres import get_db, is_connected
from backend.app.db.repositories import users as users_repo
from backend.app.schemas.auth import UserPublic
from backend.app.services.auth_service import InvalidCredentialsError


# ---- model / device ----

def get_model(request: Request):
    """Return the model loaded by the lifespan."""
    return request.app.state.model


def get_device(request: Request):
    """Return the torch device the model was loaded on."""
    return request.app.state.device


# ---- auth ----

class AuthForbiddenError(AppError):
    code = "forbidden"
    http_status = 403


async def get_current_user(request: Request) -> UserPublic:
    """Return the user carried by the access_token cookie.

    401 invalid_credentials when:
      - no cookie,
      - bad or expired JWT,
      - Mongo off (so we cannot look the user up),
      - user is missing or inactive.
    """
    token = request.cookies.get("access_token")
    if not token:
        raise InvalidCredentialsError("Not authenticated.")

    try:
        from backend.app.core.security import decode_access_token
        payload = decode_access_token(token)
    except Exception:
        raise InvalidCredentialsError("Invalid or expired session.")

    user_id = payload.get("sub")
    if not user_id:
        raise InvalidCredentialsError("Invalid or expired session.")

    if not is_connected():
        raise InvalidCredentialsError("Invalid or expired session.")

    db = get_db()
    user_doc = await users_repo.find_by_id(db, user_id)
    if user_doc is None or user_doc.get("status") != "active":
        raise InvalidCredentialsError("Invalid or expired session.")

    return UserPublic(
        id=str(user_doc["_id"]),
        email=user_doc["email"],
        role=user_doc.get("role", "user"),
        status=user_doc.get("status", "active"),
        is_email_verified=bool(user_doc.get("is_email_verified", False)),
        last_login_at=user_doc.get("last_login_at"),
        created_at=user_doc["created_at"],
    )


def require_role(*roles: str) -> Callable:
    """Dependency factory that enforces one of the given roles.

    Usage:
        @router.get("/admin/x", dependencies=[Depends(require_role("admin"))])
    Or:
        async def handler(user: UserPublic = Depends(require_role("admin"))):
            ...
    """
    allowed = tuple(roles)

    async def _enforce(
        current_user: UserPublic = Depends(get_current_user),
    ) -> UserPublic:
        if current_user.role not in allowed:
            raise AuthForbiddenError(
                f"This action requires role: {', '.join(allowed)}.",
                details={"required_roles": list(allowed), "your_role": current_user.role},
            )
        return current_user

    return _enforce