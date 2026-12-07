"""Admin endpoint tests (role gate + self-safety rules)."""

from __future__ import annotations


def test_admin_users_requires_auth(client):
    r = client.get("/api/v1/admin/users")
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"


def test_admin_users_denies_regular_user(client, auth_as_user):
    r = client.get("/api/v1/admin/users")
    assert r.status_code == 403
    assert r.json()["code"] == "forbidden"


def test_admin_users_as_admin_returns_503_without_mongo(client, auth_as_admin):
    # Admin role passes the gate, but the service needs Mongo.
    r = client.get("/api/v1/admin/users")
    assert r.status_code == 503
    assert r.json()["code"] == "auth_unavailable"


def test_admin_system_is_admin_only(client, auth_as_user):
    r = client.get("/api/v1/admin/system")
    assert r.status_code == 403


def test_admin_system_as_admin_returns_payload(client, auth_as_admin):
    r = client.get("/api/v1/admin/system")
    assert r.status_code == 200
    body = r.json()
    for key in (
        "environment",
        "active_region",
        "active_model",
        "model_loaded",
        "mongo_configured",
        "mongo_connected",
        "data_reachable",
        "jwt_enabled",
    ):
        assert key in body, f"missing key {key}"


def test_admin_status_bad_value_422(client, auth_as_admin):
    r = client.patch(
        "/api/v1/admin/users/abc123/status",
        json={"status": "banned"},
    )
    assert r.status_code == 422


def test_admin_role_bad_value_422(client, auth_as_admin):
    r = client.patch(
        "/api/v1/admin/users/abc123/role",
        json={"role": "superuser"},
    )
    assert r.status_code == 422


def test_admin_self_demote_forbidden(client, auth_as_admin):
    # auth_as_admin fixture sets current_user.id = "test-admin-id".
    r = client.patch(
        "/api/v1/admin/users/test-admin-id/role",
        json={"role": "user"},
    )
    # 400 admin_forbidden (self-demote guard) - comes BEFORE DB access.
    assert r.status_code == 400
    assert r.json()["code"] == "admin_forbidden"


def test_admin_self_deactivate_forbidden(client, auth_as_admin):
    r = client.patch(
        "/api/v1/admin/users/test-admin-id/status",
        json={"status": "inactive"},
    )
    assert r.status_code == 400
    assert r.json()["code"] == "admin_forbidden"