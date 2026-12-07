"""Health endpoint smoke tests."""


def test_live(client):
    r = client.get("/api/v1/health/live")
    assert r.status_code == 200
    assert r.json() == {"status": "live"}


def test_ready_shape(client):
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 200
    body = r.json()
    for key in ("status", "model_loaded", "data_reachable", "active_region", "active_model"):
        assert key in body, f"missing key {key}"


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["docs"] == "/docs"