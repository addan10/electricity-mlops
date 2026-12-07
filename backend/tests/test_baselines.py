"""Unit tests for the honest-baselines metric helpers.

These do not touch disk; they only check the math so the numbers in
docs/PROJECT_LOG.md are trustworthy.
"""

from __future__ import annotations

import numpy as np
import pytest


from backend.scripts.compute_baselines import (
    _climatology_dow_hour,
    _lagged_prediction,
    _mae,
    _mape,
    _metrics,
    _rmse,
    _score_on_window,
    _smape,
)


# ---- MAE ----

def test_mae_zero_when_identical():
    assert _mae(np.array([1.0, 2.0, 3.0]), np.array([1.0, 2.0, 3.0])) == 0


def test_mae_known_value():
    assert _mae(np.array([1.0, 2.0, 3.0]), np.array([2.0, 3.0, 4.0])) == 1.0


# ---- RMSE ----

def test_rmse_zero_when_identical():
    assert _rmse(np.array([5.0, 5.0]), np.array([5.0, 5.0])) == 0


def test_rmse_known_value():
    # Errors: -3 and 3 -> squared mean 9 -> sqrt 3
    assert _rmse(np.array([10.0, 10.0]), np.array([7.0, 13.0])) == pytest.approx(3.0)


# ---- MAPE ----

def test_mape_drops_zero_truths():
    # Only the (100, 90) pair is counted: |100-90|/100 = 10%.
    result = _mape(np.array([0.0, 100.0]), np.array([0.0, 90.0]))
    assert result == pytest.approx(10.0)


def test_mape_all_zero_truths_is_nan():
    result = _mape(np.array([0.0, 0.0]), np.array([1.0, 2.0]))
    assert np.isnan(result)


# ---- sMAPE ----

def test_smape_on_known_values():
    y = np.array([100.0])
    yh = np.array([120.0])
    # |100-120| / ((100+120)/2) = 20/110 = 0.1818... -> 18.18%
    assert _smape(y, yh) == pytest.approx(18.1818, abs=1e-3)


# ---- _metrics bundle ----

def test_metrics_bundle_has_expected_keys():
    m = _metrics(np.array([1.0, 2.0]), np.array([1.0, 2.0]))
    for k in ("MAE_MW", "RMSE_MW", "MAPE_percent", "sMAPE_percent"):
        assert k in m


# ---- lagged prediction ----

def test_lagged_prediction_shifts_and_drops_head():
    import pandas as pd
    df = pd.DataFrame(
        {
            "timestamp_utc": pd.date_range("2024-01-01", periods=5, freq="h", tz="UTC"),
            "demand_mw": [10.0, 20.0, 30.0, 40.0, 50.0],
        }
    )
    out = _lagged_prediction(df, lag_hours=1)
    assert len(out) == 4
    assert list(out["predicted_mw"]) == [10.0, 20.0, 30.0, 40.0]


# ---- climatology DoW x hour ----

def test_climatology_builds_lookup_from_pre_window():
    import pandas as pd
    # Need enough training data to cover every (weekday, hour) key the eval
    # period will look up. 21 days of hourly data covers 3 weeks, so every
    # weekday appears in both train and eval.
    df = pd.DataFrame(
        {
            "timestamp_utc": pd.date_range(
                "2024-01-01", periods=21 * 24, freq="h", tz="UTC"
            ),
            "demand_mw": [100.0 + (i % 24) * 10 for i in range(21 * 24)],
        }
    )
    # Train on the first 14 days; eval the remaining 7.
    train_end = df["timestamp_utc"].iloc[14 * 24]
    out = _climatology_dow_hour(df, train_end=train_end)
    # Every row in the eval portion should have a prediction, since the
    # 14-day training window saw every (weekday, hour) pair at least once.
    eval_rows = out[out["timestamp_utc"] >= train_end]
    assert len(eval_rows) == 7 * 24


# ---- window scoring ----

def test_score_on_window_filters_by_timestamp_set():
    import pandas as pd
    preds = pd.DataFrame(
        {
            "timestamp_utc": pd.date_range("2024-01-01", periods=4, freq="h", tz="UTC"),
            "demand_mw": [1.0, 2.0, 3.0, 4.0],
            "predicted_mw": [1.0, 2.0, 3.0, 4.0],
        }
    )
    eval_ts = set(preds["timestamp_utc"].iloc[:2])
    metrics, rows = _score_on_window(preds, eval_ts)
    assert rows == 2
    assert metrics["MAE_MW"] == 0.0