
from pathlib import Path
import json

import pandas as pd


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw" 
REPORT_DIR = PROJECT_ROOT / "data" / "validation"


# Required dataset columns
REQUIRED_COLUMNS = {
    "electricity": [
        "Data Date",
        "Demand (MW)",
        "UTC Time at End of Hour",
        "CITY",
    ],
    "weather": [
        "YEAR",
        "MO",
        "DY",
        "HR",
        "T2M",
        "RH2M",
        "PRECTOTCORR",
    ],
    "combined": [
        "Data Date",
        "Demand (MW)",
        "UTC Time at End of Hour",
        "CITY",
        "T2M",
        "RH2M",
    ],
}


def load_csv(file_name: str) -> pd.DataFrame:
    """Load a CSV file from the raw data directory."""

    file_path = RAW_DATA_DIR / file_name

    if not file_path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {file_path}"
        )

    df = pd.read_csv(file_path)

    if df.empty:
        raise ValueError(f"Dataset is empty: {file_name}")

    return df


def validate_schema(
    df: pd.DataFrame,
    dataset_name: str
) -> None:
    """Check whether required columns exist."""

    required = REQUIRED_COLUMNS[dataset_name]

    missing_columns = [
        col for col in required
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{dataset_name}: Missing columns: "
            f"{missing_columns}"
        )


def create_timestamps(
    df: pd.DataFrame,
    dataset_name: str
) -> pd.DataFrame:
    """Create a standardized timestamp column."""

    df = df.copy()

    if dataset_name in ["electricity", "combined"]:

        df["timestamp"] = pd.to_datetime(
            df["UTC Time at End of Hour"],
            format="mixed",
            utc=True,
            errors="coerce"
        )

    elif dataset_name == "weather":

        df["timestamp"] = pd.to_datetime(
            {
                "year": df["YEAR"],
                "month": df["MO"],
                "day": df["DY"],
            },
            errors="coerce",
            utc=True
        )

        # Weather HR represents the hour of day (0-23).
        df["timestamp"] += pd.to_timedelta(
            df["HR"],
            unit="h"
        )

    if df["timestamp"].isna().any():
        raise ValueError(
            f"{dataset_name}: Invalid timestamps found."
        )

    return df


def generate_dataset_summary(
    datasets: dict
) -> dict:
    """Generate an initial report for all datasets."""

    report = {}

    for name, df in datasets.items():

        report[name] = {
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "column_names": list(df.columns),
            "missing_values": {
                col: int(count)
                for col, count in
                df.isna().sum().items()
            },
            "duplicate_timestamps": int(
                df["timestamp"].duplicated().sum()
            ),
            "timestamp_start": str(
                df["timestamp"].min()
            ),
            "timestamp_end": str(
                df["timestamp"].max()
            ),
        }

    return report


def load_all_datasets() -> dict:
    """Load and inspect all source datasets."""

    print("\nStarting data ingestion...\n")

    datasets = {
        "electricity": load_csv("COLUMBUS.csv"),
        "weather": load_csv("COLUMBUS_WEATHER.csv"),
        "combined": load_csv("COLUMBUS_COMBINED.csv"),
    }

    # Validate schemas and create timestamps.
    for name, df in datasets.items():

        validate_schema(df, name)

        datasets[name] = create_timestamps(
            df,
            name
        )

        print(
            f"{name}: {len(df):,} records loaded."
        )

    # Generate report.
    report = generate_dataset_summary(datasets)

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    report_path = REPORT_DIR / "ingestion_report.json"

    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=4
        )

    print("\nIngestion completed successfully.")

    print(f"Report saved at: {report_path}")

    return datasets


if __name__ == "__main__":

    datasets = load_all_datasets()

    print("\nDataset Summary:")

    for name, df in datasets.items():

        print(f"\n{name.upper()}")
        print(f"Shape: {df.shape}")
        print(f"Timestamp range:")
        print(
            df["timestamp"].min(),
            "to",
            df["timestamp"].max()
        )

        print("\nFirst 3 records:")
        print(df.head(3).to_string(index=False))
