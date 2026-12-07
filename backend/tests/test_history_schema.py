"""History ingestion schema + endpoint role tests."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.app.schemas.history import (
    HistoryIngestionRequest,
    HourlyObservation,
)


def _good_obs(**overrides):
    base = dict(
        timestamp_utc=datetime(2024, 6, 15, 12, 0, tzinfo=timezone.utc),
        demand_mw=1234.5,
        t2m=22.0,
        t2mdew=10.0,
        t2mwet=15.0,
        qv2m=5.0,
        rh2m=55.0,
        prectotcorr=0.0,
    )
    base.update(overrides)
    return base


# ---- schema validation ----

def test_valid_observation():
    obs = HourlyObservation(**_good_obs())
    assert obs.demand_mw == 1234.5


def test_timestamp_must_be_timezone_aware():
    with pytest.raises(Exception):
        HourlyObservation(**_good_obs(timestamp_utc=datetime(2024, 6, 15, 12, 0)))


def test_demand_must_be_positive():
    with pytest.raises(Exception):
        HourlyObservation(**_good_obs(demand_mw=-1.0))
    with pytest.raises(Exception):
        HourlyObservation(**_good_obs(demand_mw=0.0))


def test_rh2m_bounds():
    with pytest.raises(Exception):
        HourlyObservation(**_good_obs(rh2m=150.0))
    with pytest.raises(Exception):
        HourlyObservation(**_good_obs(rh2m=-1.0))


def test_precipitation_non_negative():
    with pytest.raises(Exception):
        HourlyObservation(**_good_obs(prectotcorr=-0.1))


def test_batch_limits():
    good = HourlyObservation(**_good_obs())
    with pytest.raises(Exception):
        HistoryIngestionRequest(records=[])
    req = HistoryIngestionRequest(records=[good])
    assert len(req.records) == 1
    with pytest.raises(Exception):
        HistoryIngestionRequest(records=[good] * 1001)


def test_extra_fields_forbidden():
    with pytest.raises(Exception):
        HourlyObservation(**_good_obs(unexpected="x"))


# ---- endpoint role protection ----

_payload = {
    "records": [
        {
            "timestamp_utc": "2024-06-15T12:00:00+00:00",
            "demand_mw": 1234.5,
            "t2m": 22.0,
            "t2mdew": 10.0,
            "t2mwet": 15.0,
            "qv2m": 5.0,
            "rh2m": 55.0,
            "prectotcorr": 0.0,
        }
    ]
}


def test_history_post_requires_auth(client):
    r = client.post("/api/v1/history", json=_payload)
    assert r.status_code == 401


def test_history_post_denies_regular_user(client, auth_as_user):
    r = client.post("/api/v1/history", json=_payload)
    assert r.status_code == 403
    assert r.json()["code"] == "forbidden"


def test_history_readiness_is_public(client):
    # Mongo off + no cleaned CSV loaded in a test env can raise, but auth must not gate it.
    r = client.get("/api/v1/history/readiness")
    assert r.status_code in (200, 422, 500)  # we only assert "not 401 or 403"
    assert r.status_code not in (401, 403)