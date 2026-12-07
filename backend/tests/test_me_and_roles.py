"""Tests for /auth/me and the require_role dependency."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.app.schemas.auth import UserPublic


def test_me_requires_cookie(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"


def test_me_rejects_garbage_cookie(client):
    client.cookies.set("access_token", "not-a-valid-jwt")
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"


@pytest.mark.asyncio
async def test_require_role_rejects_wrong_role():
    """Unit test for require_role: user role cannot pass an admin gate."""
    from backend.app.api.deps import AuthForbiddenError, require_role

    user = UserPublic(
        id="x",
        email="a@b.com",
        role="user",
        status="active",
        created_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    admin_only = require_role("admin")
    with pytest.raises(AuthForbiddenError):
        await admin_only(current_user=user)


@pytest.mark.asyncio
async def test_require_role_accepts_matching_role():
    from backend.app.api.deps import require_role

    admin = UserPublic(
        id="x",
        email="a@b.com",
        role="admin",
        status="active",
        created_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    admin_or_user = require_role("admin", "user")
    returned = await admin_or_user(current_user=admin)
    assert returned is admin