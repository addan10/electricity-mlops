"""Auth: schema, security, and endpoint-without-mongo tests."""

from __future__ import annotations

import pytest

from backend.app.schemas.auth import LoginRequest, RegisterRequest


# ---- schema tests (no Mongo, no secrets) ----

def test_register_requires_letter_and_digit():
    with pytest.raises(Exception):
        RegisterRequest(email="a@b.com", password="xxxxxxxxxx")
    with pytest.raises(Exception):
        RegisterRequest(email="a@b.com", password="1234567890")
    RegisterRequest(email="a@b.com", password="abcdef1234")


def test_register_min_length():
    with pytest.raises(Exception):
        RegisterRequest(email="a@b.com", password="abc1")


def test_register_requires_valid_email():
    with pytest.raises(Exception):
        RegisterRequest(email="not-an-email", password="abcdef1234")


def test_register_forbids_extras():
    with pytest.raises(Exception):
        RegisterRequest(
            email="a@b.com",
            password="abcdef1234",
            role="admin",
        )


def test_login_accepts_short_password():
    LoginRequest(email="a@b.com", password="x")


# ---- security tests (need argon2-cffi) ----

try:
    import argon2  # noqa: F401
    _has_argon2 = True
except ImportError:
    _has_argon2 = False


@pytest.mark.skipif(not _has_argon2, reason="argon2-cffi not installed")
def test_hash_password_is_salted_and_verifies():
    from backend.app.core.security import hash_password, verify_password
    a = hash_password("abcdef1234")
    b = hash_password("abcdef1234")
    assert a != b
    assert verify_password(a, "abcdef1234")
    assert verify_password(b, "abcdef1234")
    assert not verify_password(a, "wrong-password")


# ---- JWT tests (need pyjwt) ----

try:
    import jwt  # noqa: F401
    _has_jwt = True
except ImportError:
    _has_jwt = False


@pytest.mark.skipif(not _has_jwt, reason="pyjwt not installed")
def test_access_token_roundtrip(monkeypatch):
    import os
    monkeypatch.setenv("JWT_ACCESS_SECRET", "x" * 40)
    monkeypatch.setenv("JWT_REFRESH_SECRET", "y" * 40)

    from backend.app.core.settings import get_settings
    get_settings.cache_clear()

    from backend.app.core.security import (
        create_access_token,
        decode_access_token,
    )
    token, ttl = create_access_token(user_id="u1", email="a@b.com", role="user")
    assert ttl > 0
    payload = decode_access_token(token)
    assert payload["sub"] == "u1"
    assert payload["role"] == "user"
    assert payload["type"] == "access"

    # Clear cache so other tests see fresh settings.
    get_settings.cache_clear()


@pytest.mark.skipif(not _has_jwt, reason="pyjwt not installed")
def test_refresh_token_cross_use_rejected(monkeypatch):
    monkeypatch.setenv("JWT_ACCESS_SECRET", "x" * 40)
    monkeypatch.setenv("JWT_REFRESH_SECRET", "y" * 40)

    from backend.app.core.settings import get_settings
    get_settings.cache_clear()

    from backend.app.core.security import (
        create_access_token,
        decode_refresh_token,
    )
    access, _ = create_access_token(user_id="u1", email="a@b.com", role="user")
    # Decoding an access token as a refresh token must fail.
    with pytest.raises(Exception):
        decode_refresh_token(access)

    get_settings.cache_clear()


# ---- settings validation ----

def test_short_jwt_secret_is_rejected(monkeypatch):
    monkeypatch.setenv("JWT_ACCESS_SECRET", "too_short")
    from backend.app.core.settings import get_settings, Settings  # noqa
    get_settings.cache_clear()
    with pytest.raises(Exception):
        Settings()  # constructing should fail validation
    get_settings.cache_clear()


# ---- endpoint behaviour (Mongo off, secrets unset in test env) ----

def test_register_returns_503_when_mongo_off(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "a@b.com", "password": "abcdef1234"},
    )
    assert r.status_code == 503
    assert r.json()["code"] == "auth_unavailable"


def test_login_returns_503_when_mongo_off(client):
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "a@b.com", "password": "abcdef1234"},
    )
    assert r.status_code == 503


def test_refresh_without_cookie_returns_401(client):
    r = client.post("/api/v1/auth/refresh")
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"


def test_logout_without_cookie_returns_200(client):
    r = client.post("/api/v1/auth/logout")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True


def test_register_validation_422(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "short"},
    )
    assert r.status_code == 422