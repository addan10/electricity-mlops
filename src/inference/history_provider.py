
"""
Unified history provider.

Combines the original historical dataset with incoming live observations.
Live observations take priority when timestamps overlap.
"""

from pathlib import Path

import numpy as np
import pandas as pd


# Resolve the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Dataset locations.
HISTORICAL_PATH = (
    PROJECT_ROOT / "data" / "processed" / "columbus_cleaned.csv"
)

LIVE_PATH = (
    PROJECT_ROOT / "data" / "live" / "demand_history.csv"
)

# Required model feature columns.
FEATURE_COLUMNS = [
    "Demand (MW)",
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]

TIMESTAMP_COLUMN = "UTC Time at End of Hour"

ALL_COLUMNS = [
    TIMESTAMP_COLUMN,
    *FEATURE_COLUMNS,
]


def load_dataset(path, dataset_name):
    """
    Load and validate one historical or live dataset.

    Args:
        path: CSV file path.
        dataset_name: Dataset name for error messages.

    Returns:
        pandas.DataFrame: Validated observations.
    """

    if not path.exists():
        if dataset_name == "live":
            # Live history may not exist before the first ingestion.
            return pd.DataFrame(columns=ALL_COLUMNS)

        raise FileNotFoundError(
            f"{dataset_name} dataset not found: {path}"
        )

    # Load CSV data.
    data = pd.read_csv(path)

    # Validate required columns.
    missing_columns = [
        column
        for column in ALL_COLUMNS
        if column not in data.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{dataset_name} dataset is missing columns: "
            f"{missing_columns}"
        )

    # Keep only the model-required columns.
    data = data[ALL_COLUMNS].copy()

    # Parse timestamps as UTC.
    data[TIMESTAMP_COLUMN] = pd.to_datetime(
        data[TIMESTAMP_COLUMN],
        utc=True,
        errors="raise",
    )

    # Convert model features to numeric values.
    data[FEATURE_COLUMNS] = data[FEATURE_COLUMNS].apply(
        pd.to_numeric,
        errors="coerce",
    )

    # Reject invalid or missing feature values.
    values = data[FEATURE_COLUMNS].to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError(
            f"{dataset_name} dataset contains invalid feature values."
        )

    # Reject duplicate timestamps within a dataset.
    if data[TIMESTAMP_COLUMN].duplicated().any():
        raise ValueError(
            f"{dataset_name} dataset contains duplicate timestamps."
        )

    return data


def load_unified_history():
    """
    Combine historical and live observations.

    Live records override historical records when timestamps match.

    Returns:
        pandas.DataFrame: Combined observations sorted by UTC timestamp.
    """

    # Load original historical observations.
    historical = load_dataset(
        HISTORICAL_PATH,
        "historical",
    )

    # Load incoming live observations.
    live = load_dataset(
        LIVE_PATH,
        "live",
    )

    # Combine both datasets.
    combined = pd.concat(
        [historical, live],
        ignore_index=True,
    )

    # Live records are appended last, so they take priority.
    combined = combined.drop_duplicates(
        subset=[TIMESTAMP_COLUMN],
        keep="last",
    )

    # Sort observations chronologically.
    combined = combined.sort_values(
        TIMESTAMP_COLUMN
    ).reset_index(drop=True)

    return combined
