"""Build the 512-hour historical context and future-weather climatology.

Feature order (must match the model's training layout):
    Demand (MW), T2M, T2MDEW, T2MWET, QV2M, RH2M, PRECTOTCORR
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from backend.app.core.settings import get_settings


FEATURE_COLUMNS = [
    "Demand (MW)",
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]
WEATHER_COLUMNS = FEATURE_COLUMNS[1:]
TIMESTAMP_COLUMN = "UTC Time at End of Hour"

CONTEXT_LENGTH = 512
LOCAL_TIMEZONE = "America/New_York"


def load_historical_data() -> pd.DataFrame:
    """Load the cleaned historical observations for the active region."""
    settings = get_settings()
    path = settings.active_region_history_csv

    if not path.exists():
        raise FileNotFoundError(f"Historical dataset not found: {path}")

    data = pd.read_csv(path)
    data[TIMESTAMP_COLUMN] = pd.to_datetime(
        data[TIMESTAMP_COLUMN], utc=True, errors="raise"
    )
    data = data.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)

    missing = [c for c in FEATURE_COLUMNS if c not in data.columns]
    if missing:
        raise ValueError(f"Missing historical columns: {missing}")

    data[FEATURE_COLUMNS] = data[FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    if data[FEATURE_COLUMNS].isna().any().any():
        raise ValueError("Historical data contains missing or invalid feature values.")

    return data


def prepare_historical_context(
    history: pd.DataFrame | None = None,
) -> tuple[np.ndarray, pd.Timestamp]:
    """Return the last 512 continuous hourly observations as float32."""
    if history is None:
        history = load_historical_data()

    if history.empty:
        raise ValueError("No historical observations are available.")

    history = history.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)
    latest = history[TIMESTAMP_COLUMN].iloc[-1]

    context_rows = [history.iloc[-1]]
    for i in range(len(history) - 2, -1, -1):
        prev = history[TIMESTAMP_COLUMN].iloc[i]
        expected = context_rows[-1][TIMESTAMP_COLUMN] - pd.Timedelta(hours=1)
        if prev != expected:
            break
        context_rows.append(history.iloc[i])
        if len(context_rows) == CONTEXT_LENGTH:
            break

    context = pd.DataFrame(context_rows[::-1]).reset_index(drop=True)
    available = len(context)
    if available < CONTEXT_LENGTH:
        raise ValueError(
            f"Insufficient continuous historical observations. "
            f"Required: {CONTEXT_LENGTH}, available: {available}, "
            f"latest: {latest.isoformat()}."
        )

    return context[FEATURE_COLUMNS].to_numpy(dtype=np.float32), latest


def prepare_future_weather(future_timestamps) -> np.ndarray:
    """Pull future weather from historical climatology by (day-of-year, local hour)."""
    settings = get_settings()
    path = settings.weather_climatology_csv

    if not path.exists():
        raise FileNotFoundError(f"Weather profile not found: {path}")

    profile = pd.read_csv(path)
    required = ["day_of_year", "local_hour", *WEATHER_COLUMNS]
    missing = [c for c in required if c not in profile.columns]
    if missing:
        raise ValueError(f"Missing weather profile columns: {missing}")

    profile = profile.set_index(["day_of_year", "local_hour"])

    timestamps = pd.DatetimeIndex(pd.to_datetime(future_timestamps, utc=True))
    local_timestamps = timestamps.tz_convert(LOCAL_TIMEZONE)
    reference = pd.to_datetime(
        [f"2024-{ts.month:02d}-{ts.day:02d}" for ts in local_timestamps]
    )
    keys = list(zip(reference.dayofyear, local_timestamps.hour))

    try:
        weather = profile.loc[keys, WEATHER_COLUMNS].to_numpy(dtype=np.float32)
    except KeyError as exc:
        raise ValueError(
            "Weather climatology missing a required day/hour combination."
        ) from exc

    if not np.isfinite(weather).all():
        raise ValueError("Future weather contains invalid numerical values.")

    return weather