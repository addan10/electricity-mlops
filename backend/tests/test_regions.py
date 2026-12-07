"""Region endpoints + multi-region forecast validation."""

from __future__ import annotations


# ---- /regions listing ----

def test_regions_lists_all(client):
    r = client.get("/api/v1/regions")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["count"] >= 1
    ids = {item["id"] for item in body["items"]}
    assert "columbus" in ids


def test_regions_columbus_entry_has_expected_fields(client):
    r = client.get("/api/v1/regions")
    items = r.json()["items"]
    columbus = next(i for i in items if i["id"] == "columbus")
    for key in ("id", "name", "timezone", "has_data", "has_model", "model_version"):
        assert key in columbus
    assert columbus["timezone"] == "America/New_York"


# ---- /regions/{id} detail ----

def test_region_detail_columbus(client):
    r = client.get("/api/v1/regions/columbus")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == "columbus"
    assert body["name"] == "Columbus"


def test_region_detail_case_insensitive(client):
    r = client.get("/api/v1/regions/COLUMBUS")
    assert r.status_code == 200
    assert r.json()["id"] == "columbus"


def test_region_detail_unknown_returns_404(client):
    r = client.get("/api/v1/regions/mars")
    assert r.status_code == 404
    assert r.json()["code"] == "region_not_found"


# ---- /regions/{id}/history ----

def test_region_history_unknown_region_404(client):
    r = client.get("/api/v1/regions/mars/history")
    assert r.status_code == 404


def test_region_history_bad_resolution_422(client):
    r = client.get("/api/v1/regions/columbus/history?resolution=week")
    assert r.status_code == 422


def test_region_history_bad_limit_422(client):
    r = client.get("/api/v1/regions/columbus/history?limit=0")
    assert r.status_code == 422

    r = client.get("/api/v1/regions/columbus/history?limit=20000")
    assert r.status_code == 422


def test_region_history_region_with_no_dataset(client):
    # El Paso has no cleaned CSV in the registry.
    r = client.get("/api/v1/regions/el_paso/history")
    assert r.status_code == 503
    assert r.json()["code"] == "dataset_not_found"


# ---- /forecast region validation ----

def test_forecast_rejects_unknown_region(client, auth_as_user):
    r = client.get("/api/v1/forecast?region=mars")
    assert r.status_code == 404
    assert r.json()["code"] == "region_not_found"


def test_forecast_rejects_region_without_model(client, auth_as_user):
    r = client.get("/api/v1/forecast?region=lincoln")
    assert r.status_code == 503
    assert r.json()["code"] == "region_not_ready"