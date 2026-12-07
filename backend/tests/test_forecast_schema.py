"""Forecast schema + endpoint tests."""

from __future__ import annotations

from datetime import datetime, timezone

from backend.app.schemas.forecast import (
    ForecastListResponse,
    ForecastPoint,
    ForecastQuantiles,
    ForecastResponse,
    ForecastSummary,
)


# ---- schema ----

def test_forecast_response_builds():
    sample = ForecastResponse(
        region="columbus",
        horizon_hours=30,
        forecast_count=1,
        model_version="granite-electricity-finetuned@deadbeef",
        weather_source="historical_climatology",
        forecast=[
            ForecastPoint(
                timestamp_utc=datetime(2024, 6, 15, 12, 0, tzinfo=timezone.utc),
                predicted_demand_mw=1234.5,
                quantiles=None,
            )
        ],
    )
    assert sample.success is True
    assert sample.forecast_id is None


def test_forecast_response_accepts_id():
    sample = ForecastResponse(
        region="columbus",
        horizon_hours=30,
        forecast_count=0,
        model_version="x@y",
        weather_source="historical_climatology",
        forecast=[],
    )
    sample.forecast_id = "abc123"
    assert sample.forecast_id == "abc123"


def test_quantiles_shape():
    q = ForecastQuantiles(
        q10=1, q20=2, q30=3, q40=4, q50=5, q60=6, q70=7, q80=8, q90=9
    )
    assert q.q50 == 5


def test_forecast_summary_and_list():
    s = ForecastSummary(
        id="abc",
        region="columbus",
        horizon_hours=30,
        model_version="x@y",
        created_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
        first_timestamp_utc=datetime(2024, 1, 1, 1, tzinfo=timezone.utc),
    )
    lst = ForecastListResponse(count=1, items=[s])
    assert lst.success is True


# ---- endpoint auth ----

def test_forecast_requires_auth(client):
    r = client.get("/api/v1/forecast")
    assert r.status_code == 401


def test_forecasts_list_requires_auth(client):
    r = client.get("/api/v1/forecasts")
    assert r.status_code == 401


def test_forecasts_list_empty_when_authed(client, auth_as_user):
    r = client.get("/api/v1/forecasts")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["count"] == 0
    assert body["items"] == []


def test_forecasts_list_limit_bounds_enforced(client, auth_as_user):
    r = client.get("/api/v1/forecasts?limit=0")
    assert r.status_code == 422

    r = client.get("/api/v1/forecasts?limit=300")
    assert r.status_code == 422