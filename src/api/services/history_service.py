
"""
Live history storage service.

Stores incoming hourly demand and weather observations in CSV.
Existing timestamps are updated instead of duplicated.
"""

from pathlib import Path
import os

import numpy as np
import pandas as pd


# Resolve the project root directory.
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Define the live history CSV location.
HISTORY_PATH = (
    PROJECT_ROOT / "data" / "live" / "demand_history.csv"
)

# Define the CSV columns and their storage order.
HISTORY_COLUMNS = [
    "UTC Time at End of Hour",
    "Demand (MW)",
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]

# Map API input fields to CSV column names.
FIELD_MAPPING = {
    "timestamp_utc": "UTC Time at End of Hour",
    "demand_mw": "Demand (MW)",
    "t2m": "T2M",
    "t2mdew": "T2MDEW",
    "t2mwet": "T2MWET",
    "qv2m": "QV2M",
    "rh2m": "RH2M",
    "prectotcorr": "PRECTOTCORR",
}

# Identify all numeric columns.
NUMERIC_COLUMNS = HISTORY_COLUMNS[1:]


def initialize_history_file():
    """
    Create the live history CSV with headers if it does not exist.
    """

    HISTORY_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if not HISTORY_PATH.exists():
        pd.DataFrame(
            columns=HISTORY_COLUMNS
        ).to_csv(
            HISTORY_PATH,
            index=False,
        )


def validate_records(records):
    """
    Validate and normalize incoming observation records.

    Args:
        records: List of API observation dictionaries.

    Returns:
        pandas.DataFrame: Validated records in CSV column format.
    """

    if not records:
        raise ValueError("At least one observation is required.")

    # Convert API field names into CSV column names.
    normalized_records = []

    for record in records:

        missing_fields = [
            field
            for field in FIELD_MAPPING
            if field not in record
        ]

        if missing_fields:
            raise ValueError(
                f"Missing required fields: {missing_fields}"
            )

        normalized_records.append({
            csv_column: record[api_field]
            for api_field, csv_column in FIELD_MAPPING.items()
        })

    data = pd.DataFrame(normalized_records)

    # Parse timestamps and require explicit timezone information.
    parsed_timestamps = []

    for timestamp in data["UTC Time at End of Hour"]:

        parsed = pd.Timestamp(timestamp)

        if parsed.tzinfo is None:
            raise ValueError(
                "Timestamps must include a timezone or UTC offset."
            )

        parsed_timestamps.append(
            parsed.tz_convert("UTC")
        )

    data["UTC Time at End of Hour"] = pd.to_datetime(
        parsed_timestamps,
        utc=True,
    )

    # Require timestamps to be aligned to full hours.
    aligned_to_hour = (
        (data["UTC Time at End of Hour"].dt.minute == 0)
        & (data["UTC Time at End of Hour"].dt.second == 0)
        & (data["UTC Time at End of Hour"].dt.microsecond == 0)
    )

    if not aligned_to_hour.all():
        raise ValueError(
            "Observation timestamps must be aligned to full hours."
        )

    # Convert all model features to numeric values.
    data[NUMERIC_COLUMNS] = data[NUMERIC_COLUMNS].apply(
        pd.to_numeric,
        errors="coerce",
    )

    # Reject missing, infinite, or invalid numerical values.
    values = data[NUMERIC_COLUMNS].to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError(
            "Observation features must contain finite numeric values."
        )

    # Apply basic physical validation.
    if (data["Demand (MW)"] <= 0).any():
        raise ValueError("Demand must be greater than zero.")

    if not data["RH2M"].between(0, 100).all():
        raise ValueError(
            "Relative humidity must be between 0 and 100."
        )

    if (data["PRECTOTCORR"] < 0).any():
        raise ValueError(
            "Precipitation cannot be negative."
        )

    # Reject duplicate timestamps within the incoming request.
    if data["UTC Time at End of Hour"].duplicated().any():
        raise ValueError(
            "Duplicate timestamps found in the incoming records."
        )

    return data[HISTORY_COLUMNS]


def upsert_history(records):
    """
    Insert new observations or update existing timestamps.

    Args:
        records: List of API observation dictionaries.

    Returns:
        dict: Storage operation summary.
    """

    # Validate incoming observations first.
    incoming = validate_records(records)

    # Ensure the storage file exists.
    initialize_history_file()

    # Load existing live observations.
    existing = pd.read_csv(
        HISTORY_PATH,
        parse_dates=["UTC Time at End of Hour"],
    )

    # Normalize existing timestamps and numeric columns.
    if not existing.empty:

        existing["UTC Time at End of Hour"] = pd.to_datetime(
            existing["UTC Time at End of Hour"],
            utc=True,
            errors="raise",
        )

        existing[NUMERIC_COLUMNS] = existing[
            NUMERIC_COLUMNS
        ].apply(
            pd.to_numeric,
            errors="raise",
        )

    # Count timestamps that already exist.
    existing_timestamps = set(
        existing["UTC Time at End of Hour"]
    )

    updated_count = sum(
        timestamp in existing_timestamps
        for timestamp in incoming["UTC Time at End of Hour"]
    )

    inserted_count = len(incoming) - updated_count

    # Combine existing and incoming observations.
    combined = pd.concat(
        [existing, incoming],
        ignore_index=True,
    )

    # Incoming records take priority for matching timestamps.
    combined = combined.drop_duplicates(
        subset=["UTC Time at End of Hour"],
        keep="last",
    )

    # Keep observations chronologically sorted.
    combined = combined.sort_values(
        "UTC Time at End of Hour"
    ).reset_index(drop=True)

    # Write to a temporary file before replacing the original.
    temporary_path = HISTORY_PATH.with_suffix(".tmp")

    try:
        combined.to_csv(
            temporary_path,
            index=False,
        )

        # Replace the original CSV after successful writing.
        os.replace(
            temporary_path,
            HISTORY_PATH,
        )

    finally:
        # Remove a leftover temporary file after a failed write.
        if temporary_path.exists():
            temporary_path.unlink()

    return {
        "success": True,
        "inserted_count": inserted_count,
        "updated_count": updated_count,
        "total_records": len(combined),
        "latest_timestamp_utc": (
            combined["UTC Time at End of Hour"]
            .max()
            .isoformat()
        ),
    }


def get_history_readiness():
    """
    Check whether enough continuous hourly observations
    are available for Granite forecasting.

    Returns:
        dict: Forecast readiness information.
    """

    # Import here to avoid unnecessary module-level dependencies.
    from src.inference.history_provider import load_unified_history

    # Granite requires 512 historical hourly observations.
    required_observations = 512

    # Load combined historical and live observations.
    history = load_unified_history()

    # Handle empty history.
    if history.empty:
        return {
            "success": True,
            "forecast_ready": False,
            "required_observations": required_observations,
            "available_observations": 0,
            "missing_observations": required_observations,
            "latest_timestamp_utc": None,
        }

    # Sort observations chronologically.
    history = history.sort_values(
        "UTC Time at End of Hour"
    ).reset_index(drop=True)

    # Get the latest available timestamp.
    latest_timestamp = history[
        "UTC Time at End of Hour"
    ].iloc[-1]

    # Count consecutive hourly observations backwards.
    available = 1

    for index in range(len(history) - 2, -1, -1):

        current_timestamp = history[
            "UTC Time at End of Hour"
        ].iloc[index + 1]

        previous_timestamp = history[
            "UTC Time at End of Hour"
        ].iloc[index]

        # Stop counting when an hourly gap is found.
        if (
            current_timestamp - previous_timestamp
        ) != pd.Timedelta(hours=1):
            break

        available += 1

        # Stop once the required context is available.
        if available >= required_observations:
            break

    # Calculate how many observations are still missing.
    missing = max(
        0,
        required_observations - available,
    )

    return {
        "success": True,
        "forecast_ready": available >= required_observations,
        "required_observations": required_observations,
        "available_observations": available,
        "missing_observations": missing,
        "latest_timestamp_utc": latest_timestamp.isoformat(),
    }
