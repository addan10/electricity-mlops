"""Shared pytest fixtures for the backend test suite.

Design:
  - `_fake_model` (autouse) replaces load_model so the lifespan does not
    try to import torch or load the real model.
  - `_reset_rate_limit` (autouse) clears the in-memory rate limiter
    between tests so they don't interfere.
  - `app` returns the FastAPI app with get_settings cache cleared.
  - `client` wraps `app` in a TestClient.
  - `auth_as_user` / `auth_as_admin` override get_current_user with a
    fake UserPublic for routes that need auth.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _fake_model(monkeypatch):
    """Replace load_model with a no-op so TestClient lifespan doesn't fail."""
    def fake_load_model():
        return None, None
    monkeypatch.setattr("backend.app.core.lifespan.load_model", fake_load_model)


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    """Clear the in-memory rate limiter between tests."""
    from backend.app.core.rate_limit import _reset_all_limiters
    _reset_all_limiters()
    yield
    _reset_all_limiters()


@pytest.fixture
def app():
    from backend.app.core.settings import get_settings
    get_settings.cache_clear()
    from backend.app.main import app as _app
    yield _app
    # Clear any dependency overrides a test may have installed.
    _app.dependency_overrides.clear()


@pytest.fixture
def client(app):
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        yield c


def _fake_user(role: str):
    from backend.app.schemas.auth import UserPublic
    return UserPublic(
        id=f"test-{role}-id",
        email=f"{role}@example.com",
        role=role,
        status="active",
        created_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )


@pytest.fixture
def auth_as_user(app):
    """Inject a fake authenticated 'user' into get_current_user."""
    from backend.app.api.deps import get_current_user
    fake = _fake_user("user")

    async def _resolve():
        return fake

    app.dependency_overrides[get_current_user] = _resolve
    yield fake
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture
def auth_as_admin(app):
    """Inject a fake authenticated 'admin' into get_current_user."""
    from backend.app.api.deps import get_current_user
    fake = _fake_user("admin")

    async def _resolve():
        return fake

    app.dependency_overrides[get_current_user] = _resolve
    yield fake
    app.dependency_overrides.pop(get_current_user, None)