"""Error envelope tests."""


def test_404_uses_envelope(client):
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404
    body = r.json()
    for key in ("code", "message"):
        assert key in body


def test_validation_envelope(client, auth_as_user):
    # Patch 24 gated /forecast behind auth; use auth_as_user so the request
    # gets past the gate and hits the query-param validator.
    r = client.get("/api/v1/forecast?horizon=10")
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "validation_error"
    assert "errors" in body["details"]