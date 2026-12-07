
"""
Prepare historical demand and future weather inputs for Granite inference.

Feature order must remain:
Demand (MW), T2M, T2MDEW, T2MWET, QV2M, RH2M, PRECTOTCORR.
"""

from pathlib import Path

import numpy as np
import pandas as pd


# Resolve project paths.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

HISTORY_PATH = (
    PROJECT_ROOT / "data" / "processed" / "columbus_cleaned.csv"
)

WEATHER_PROFILE_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "weather_climatology"
    / "historical_weather_profile.csv"
)

# Model feature order.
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

# Model configuration.
CONTEXT_LENGTH = 512
LOCAL_TIMEZONE = "America/New_York"


def load_historical_data():
    """
    Load and validate historical demand and weather observations.

    Returns:
        pandas.DataFrame: Historical observations sorted by UTC timestamp.
    """

    if not HISTORY_PATH.exists():
        raise FileNotFoundError(
            f"Historical dataset not found: {HISTORY_PATH}"
        )

    # Load historical observations.
    data = pd.read_csv(HISTORY_PATH)

    # Parse timestamps as timezone-aware UTC values.
    data["UTC Time at End of Hour"] = pd.to_datetime(
        data["UTC Time at End of Hour"],
        utc=True,
        errors="raise",
    )

    # Sort observations chronologically.
    data = data.sort_values(
        "UTC Time at End of Hour"
    ).reset_index(drop=True)

    # Ensure all required features exist.
    missing_columns = [
        column
        for column in FEATURE_COLUMNS
        if column not in data.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing historical columns: {missing_columns}"
        )

    # Reject missing or non-numeric model features.
    data[FEATURE_COLUMNS] = data[FEATURE_COLUMNS].apply(
        pd.to_numeric,
        errors="coerce",
    )

    if data[FEATURE_COLUMNS].isna().any().any():
        raise ValueError(
            "Historical data contains missing or invalid feature values."
        )

    return data



def prepare_historical_context(history=None):
    """
    Prepare the latest 512 continuous hourly observations.

    Args:
        history: Optional historical DataFrame.

    Returns:
        tuple: Historical context array and its final UTC timestamp.
    """

    if history is None:
        history = load_historical_data()

    if history.empty:
        raise ValueError("No historical observations are available.")

    # Sort observations chronologically.
    history = history.sort_values(
        "UTC Time at End of Hour"
    ).reset_index(drop=True)

    # Identify the latest observation.
    latest_timestamp = history[
        "UTC Time at End of Hour"
    ].iloc[-1]

    # Start with the latest observation.
    context_rows = [history.iloc[-1]]

    # Walk backwards and stop at the first missing hour.
    for index in range(len(history) - 2, -1, -1):

        previous_timestamp = history[
            "UTC Time at End of Hour"
        ].iloc[index]

        expected_timestamp = (
            context_rows[-1]["UTC Time at End of Hour"]
            - pd.Timedelta(hours=1)
        )

        if previous_timestamp != expected_timestamp:
            break

        context_rows.append(history.iloc[index])

        if len(context_rows) == CONTEXT_LENGTH:
            break

    # Reverse rows into chronological order.
    context = pd.DataFrame(
        context_rows[::-1]
    ).reset_index(drop=True)

    available = len(context)
    missing = CONTEXT_LENGTH - available

    if available < CONTEXT_LENGTH:
        raise ValueError(
            "Insufficient continuous historical observations. "
            f"Required: {CONTEXT_LENGTH}, "
            f"Available: {available}, "
            f"Missing: {missing}, "
            f"Latest timestamp: {latest_timestamp.isoformat()}. "
            "Forecast cannot be generated."
        )

    # Convert features to float32.
    context_values = context[FEATURE_COLUMNS].to_numpy(
        dtype=np.float32
    )

    return context_values, latest_timestamp



def prepare_future_weather(future_timestamps):
    """
    Generate future weather features using historical climatology.

    Args:
        future_timestamps: Future timezone-aware UTC timestamps.

    Returns:
        numpy.ndarray: Future weather features with shape [horizon, 6].
    """

    if not WEATHER_PROFILE_PATH.exists():
        raise FileNotFoundError(
            f"Weather profile not found: {WEATHER_PROFILE_PATH}"
        )

    # Load historical weather climatology.
    profile = pd.read_csv(WEATHER_PROFILE_PATH)

    # Validate required profile columns.
    required_columns = [
        "day_of_year",
        "local_hour",
        *WEATHER_COLUMNS,
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in profile.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing weather profile columns: {missing_columns}"
        )

    # Create a lookup using calendar day and local hour.
    profile = profile.set_index(
        ["day_of_year", "local_hour"]
    )

    # Normalize input timestamps to UTC.
    timestamps = pd.DatetimeIndex(
        pd.to_datetime(future_timestamps, utc=True)
    )

    # Convert UTC timestamps to Columbus local time.
    local_timestamps = timestamps.tz_convert(
        LOCAL_TIMEZONE
    )

    # Use a leap-year calendar for stable day-of-year lookup.
    reference_dates = pd.to_datetime(
        [
            f"2024-{timestamp.month:02d}-{timestamp.day:02d}"
            for timestamp in local_timestamps
        ]
    )

    day_of_year = reference_dates.dayofyear
    local_hour = local_timestamps.hour

    # Retrieve climatology for each future timestamp.
    lookup_keys = list(
        zip(day_of_year, local_hour)
    )

    try:
        weather = profile.loc[
            lookup_keys,
            WEATHER_COLUMNS,
        ].to_numpy(dtype=np.float32)

    except KeyError as error:
        raise ValueError(
            "Weather climatology is missing a required day/hour combination."
        ) from error

    # Validate the resulting weather values.
    if not np.isfinite(weather).all():
        raise ValueError(
            "Future weather contains invalid numerical values."
        )

    return weather
