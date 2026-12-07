
"""
Electricity Demand Data Preprocessing

This module:
1. Loads original electricity data.
2. Loads weather features from the combined dataset.
3. Aligns both datasets using UTC timestamps.
4. Handles known invalid demand observations.
5. Handles missing weather observations.
6. Saves a clean dataset for feature engineering.

Important:
- Raw CSV files are never modified.
- Missing electricity demand is not artificially generated.
- Weather data is taken from the combined dataset, but electricity
  demand always comes from the original electricity dataset.
"""

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd


# ---------------------------------------------------------
# 1. PROJECT PATHS
# ---------------------------------------------------------

# Find the project root from this file's location.
# This file is inside src/preprocessing/, so parents[2]
# points to the electricity-mlops project directory.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Original raw data directory.
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw" 

# Output directory for cleaned data.
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"

# Validation directory for preprocessing reports.
VALIDATION_DIR = PROJECT_ROOT / "data" / "validation"

# Input files.
ELECTRICITY_FILE = RAW_DATA_DIR / "COLUMBUS.csv"
COMBINED_FILE = RAW_DATA_DIR / "COLUMBUS_COMBINED.csv"

# Output files.
OUTPUT_FILE = PROCESSED_DATA_DIR / "COLUMBUS_cleaned.csv"
REPORT_FILE = VALIDATION_DIR / "preprocessing_report.json"


# ---------------------------------------------------------
# 2. DATA CONFIGURATION
# ---------------------------------------------------------

# UTC timestamp column used to align electricity and weather.
TIMESTAMP_COLUMN = "UTC Time at End of Hour"

# Electricity demand column.
TARGET_COLUMN = "Demand (MW)"

# Weather columns available in the combined dataset.
WEATHER_COLUMNS = [
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]

# This value was identified during our investigation as
# an extremely suspicious demand observation.
#
# We are not deleting the original record. We are marking
# its demand as missing in the processed copy.
KNOWN_INVALID_DEMAND_VALUES = [233271.0]


# ---------------------------------------------------------
# 3. LOGGING CONFIGURATION
# ---------------------------------------------------------

# Configure readable logs so we can understand each step.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 4. LOAD ELECTRICITY DATA
# ---------------------------------------------------------

def load_electricity_data():
    """
    Load original electricity demand data.

    The original electricity dataset is our source of truth
    for demand values and timestamps.
    """

    logger.info("Loading original electricity dataset...")

    if not ELECTRICITY_FILE.exists():
        raise FileNotFoundError(
            f"Electricity file not found: {ELECTRICITY_FILE}"
        )

    # Load the original CSV without changing the raw file.
    df = pd.read_csv(ELECTRICITY_FILE)

    # Check that the required columns exist.
    required_columns = [
        TIMESTAMP_COLUMN,
        TARGET_COLUMN,
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing electricity columns: {missing_columns}"
        )

    # Convert timestamps into timezone-aware UTC datetime.
    df[TIMESTAMP_COLUMN] = pd.to_datetime(
        df[TIMESTAMP_COLUMN],
        format="mixed",
        utc=True,
        errors="coerce",
    )

    # Demand values contain commas such as "2,413".
    # Remove commas before converting the column to numbers.
    df[TARGET_COLUMN] = pd.to_numeric(
        df[TARGET_COLUMN]
        .astype("string")
        .str.replace(",", "", regex=False)
        .str.strip(),
        errors="coerce",
    )

    # Invalid timestamps cannot be used for time-series modeling.
    invalid_timestamps = df[TIMESTAMP_COLUMN].isna().sum()

    if invalid_timestamps > 0:
        logger.warning(
            "Removing %s rows with invalid timestamps.",
            invalid_timestamps,
        )

        df = df.dropna(subset=[TIMESTAMP_COLUMN])

    # Duplicate timestamps would make the hourly series ambiguous.
    duplicate_count = df[TIMESTAMP_COLUMN].duplicated().sum()

    if duplicate_count > 0:
        raise ValueError(
            f"Electricity dataset contains {duplicate_count} "
            "duplicate timestamps. Resolve them before proceeding."
        )

    # Sort observations chronologically.
    df = df.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)

    logger.info(
        "Electricity dataset loaded: %s rows",
        len(df),
    )

    return df


# ---------------------------------------------------------
# 5. LOAD WEATHER DATA
# ---------------------------------------------------------

def load_weather_data():
    """
    Extract weather features from the combined dataset.

    We intentionally do not use demand values from this file.
    Weather observations are aligned with the original
    electricity dataset using UTC timestamps.
    """

    logger.info("Loading weather data from combined dataset...")

    if not COMBINED_FILE.exists():
        raise FileNotFoundError(
            f"Combined dataset not found: {COMBINED_FILE}"
        )

    # Read the combined CSV.
    df = pd.read_csv(COMBINED_FILE)

    # Verify required columns.
    required_columns = [
        TIMESTAMP_COLUMN,
        *WEATHER_COLUMNS,
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing weather columns: {missing_columns}"
        )

    # Convert combined dataset timestamps to UTC.
    df[TIMESTAMP_COLUMN] = pd.to_datetime(
        df[TIMESTAMP_COLUMN],
        format="mixed",
        utc=True,
        errors="coerce",
    )

    # Keep only timestamp and weather features.
    # This prevents accidentally using combined demand values.
    df = df[
        [
            TIMESTAMP_COLUMN,
            *WEATHER_COLUMNS,
        ]
    ].copy()

    # Convert weather features to numeric values.
    for column in WEATHER_COLUMNS:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    # Remove invalid timestamps.
    df = df.dropna(subset=[TIMESTAMP_COLUMN])

    # Duplicate weather timestamps must be investigated.
    duplicate_count = df[TIMESTAMP_COLUMN].duplicated().sum()

    if duplicate_count > 0:
        raise ValueError(
            f"Weather dataset contains {duplicate_count} "
            "duplicate timestamps."
        )

    # Sort by time.
    df = df.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)

    logger.info(
        "Weather dataset loaded: %s rows",
        len(df),
    )

    return df


# ---------------------------------------------------------
# 6. MERGE ELECTRICITY AND WEATHER
# ---------------------------------------------------------

def merge_datasets(electricity_df, weather_df):
    """
    Merge weather features into the original electricity data.

    A left join ensures that every original electricity
    timestamp is preserved, including the six timestamps
    absent from the combined dataset.
    """

    logger.info("Merging electricity and weather datasets...")

    # Use electricity timestamps as the master timeline.
    merged_df = electricity_df.merge(
        weather_df,
        on=TIMESTAMP_COLUMN,
        how="left",
        validate="one_to_one",
        indicator=True,
    )

    # Count timestamps without a matching weather record.
    unmatched_weather = (
        merged_df["_merge"] == "left_only"
    ).sum()

    # Remove the temporary merge indicator.
    merged_df = merged_df.drop(columns=["_merge"])

    logger.info(
        "Electricity timestamps without weather match: %s",
        unmatched_weather,
    )

    return merged_df


# ---------------------------------------------------------
# 7. HANDLE INVALID DEMAND
# ---------------------------------------------------------

def clean_demand(merged_df):
    """
    Handle missing and known invalid electricity demand values.

    We do not interpolate demand because long missing periods
    exist in the historical dataset.

    Missing demand rows will be excluded from the model-ready
    output, while their counts are preserved in the report.
    """

    logger.info("Cleaning electricity demand...")

    df = merged_df.copy()

    # Count missing demand values before cleaning.
    original_missing_demand = int(
        df[TARGET_COLUMN].isna().sum()
    )

    # Identify known invalid demand observations.
    invalid_mask = df[TARGET_COLUMN].isin(
        KNOWN_INVALID_DEMAND_VALUES
    )

    invalid_count = int(invalid_mask.sum())

    # Replace suspicious observations with NaN.
    df.loc[invalid_mask, TARGET_COLUMN] = np.nan

    # Count all demand records that cannot be used.
    total_invalid_demand = int(
        df[TARGET_COLUMN].isna().sum()
    )

    # Keep only records with a valid demand target.
    # This excludes the long missing periods and the known anomaly.
    df = df.dropna(subset=[TARGET_COLUMN]).copy()

    logger.info(
        "Missing demand before cleaning: %s",
        original_missing_demand,
    )

    logger.info(
        "Known invalid demand observations: %s",
        invalid_count,
    )

    logger.info(
        "Total rows excluded due to missing/invalid demand: %s",
        total_invalid_demand,
    )

    return df, {
        "missing_demand_before_cleaning": original_missing_demand,
        "known_invalid_demand_values": invalid_count,
        "total_rows_excluded_for_invalid_demand": total_invalid_demand,
    }


# ---------------------------------------------------------
# 8. HANDLE MISSING WEATHER
# ---------------------------------------------------------

def clean_weather(df):
    """
    Handle missing weather observations.

    Only weather features are interpolated.
    Electricity demand is never interpolated here.

    Time-based interpolation is appropriate for the very small
    number of missing weather timestamps in this dataset.
    """

    logger.info("Cleaning missing weather observations...")

    df = df.copy()

    # Set timestamp as index temporarily so pandas can perform
    # interpolation based on actual time intervals.
    df = df.set_index(TIMESTAMP_COLUMN)

    # Count missing weather values before interpolation.
    missing_before = {
        column: int(df[column].isna().sum())
        for column in WEATHER_COLUMNS
    }

    # Interpolate only weather columns.
    # limit=2 prevents filling long consecutive missing periods.
    for column in WEATHER_COLUMNS:
        df[column] = df[column].interpolate(
            method="time",
            limit=2,
            limit_area="inside",
        )

    # Count missing values remaining after interpolation.
    missing_after = {
        column: int(df[column].isna().sum())
        for column in WEATHER_COLUMNS
    }

    # Restore timestamp as a normal column.
    df = df.reset_index()

    logger.info("Weather missing values before: %s", missing_before)
    logger.info("Weather missing values after: %s", missing_after)

    return df, {
        "weather_missing_before": missing_before,
        "weather_missing_after": missing_after,
    }


# ---------------------------------------------------------
# 9. FINAL DATASET PREPARATION
# ---------------------------------------------------------

def prepare_final_dataset(df):
    """
    Prepare the final cleaned dataset.

    Keep only columns useful for the next stages.
    Preserve the original UTC timestamp and demand target.
    """

    logger.info("Preparing final cleaned dataset...")

    df = df.copy()

    # Keep timestamp, demand, and weather features.
    required_columns = [
        TIMESTAMP_COLUMN,
        TARGET_COLUMN,
        *WEATHER_COLUMNS,
    ]

    df = df[required_columns]

    # Ensure chronological ordering.
    df = df.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)

    # Check that demand is numeric.
    df[TARGET_COLUMN] = pd.to_numeric(
        df[TARGET_COLUMN],
        errors="coerce",
    )

    # Ensure no missing demand values remain.
    if df[TARGET_COLUMN].isna().any():
        raise ValueError(
            "Missing demand values remain in the final dataset."
        )

    # Ensure timestamps are unique.
    if df[TIMESTAMP_COLUMN].duplicated().any():
        raise ValueError(
            "Duplicate timestamps found in the final dataset."
        )

    return df


# ---------------------------------------------------------
# 10. SAVE DATASET AND REPORT
# ---------------------------------------------------------

def save_outputs(df, report):
    """
    Save the cleaned CSV and a JSON preprocessing report.

    The report records what happened during preprocessing,
    making the process easier to audit and reproduce.
    """

    # Create output folders if they do not exist.
    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    VALIDATION_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Save cleaned dataset.
    df.to_csv(
        OUTPUT_FILE,
        index=False,
    )

    # Convert NumPy and pandas values into JSON-safe values.
    # This also prevents NaN and Infinity JSON serialization errors.
    safe_report = json.loads(
        json.dumps(
            report,
            default=str,
            allow_nan=False,
        )
    )

    # Save preprocessing report.
    with open(
        REPORT_FILE,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            safe_report,
            file,
            indent=4,
            ensure_ascii=False,
        )

    logger.info("Cleaned dataset saved: %s", OUTPUT_FILE)
    logger.info("Preprocessing report saved: %s", REPORT_FILE)


# ---------------------------------------------------------
# 11. MAIN PREPROCESSING PIPELINE
# ---------------------------------------------------------

def run_preprocessing():
    """
    Execute the complete preprocessing pipeline.

    The order matters:
    1. Load data.
    2. Merge using UTC timestamps.
    3. Clean electricity demand.
    4. Clean weather features.
    5. Prepare final dataset.
    6. Save outputs and report.
    """

    logger.info("Starting electricity preprocessing pipeline...")

    # Step 1: Load original electricity data.
    electricity_df = load_electricity_data()

    # Step 2: Load weather features.
    weather_df = load_weather_data()

    # Step 3: Merge datasets.
    merged_df = merge_datasets(
        electricity_df,
        weather_df,
    )

    # Record the number of rows before cleaning.
    rows_before_cleaning = len(merged_df)

    # Step 4: Clean missing and invalid demand.
    demand_cleaned_df, demand_report = clean_demand(
        merged_df
    )

    # Step 5: Clean missing weather features.
    weather_cleaned_df, weather_report = clean_weather(
        demand_cleaned_df
    )

    # Step 6: Prepare final dataset.
    final_df = prepare_final_dataset(
        weather_cleaned_df
    )

    # Step 7: Create a report.
    report = {
        "project": "Columbus Electricity Demand Forecasting",
        "source_electricity_rows": len(electricity_df),
        "source_weather_rows": len(weather_df),
        "rows_before_cleaning": rows_before_cleaning,
        "final_rows": len(final_df),
        "rows_removed": rows_before_cleaning - len(final_df),
        "start_timestamp": str(final_df[TIMESTAMP_COLUMN].min()),
        "end_timestamp": str(final_df[TIMESTAMP_COLUMN].max()),
        "demand_cleaning": demand_report,
        "weather_cleaning": weather_report,
        "output_file": str(OUTPUT_FILE),
    }

    # Step 8: Save final outputs.
    save_outputs(
        final_df,
        report,
    )

    logger.info("Preprocessing completed successfully!")

    # Print a small summary for the terminal.
    print("\n========== PREPROCESSING SUMMARY ==========")
    print(f"Original electricity rows: {len(electricity_df)}")
    print(f"Weather source rows:       {len(weather_df)}")
    print(f"Rows before cleaning:      {rows_before_cleaning}")
    print(f"Final cleaned rows:        {len(final_df)}")
    print(f"Rows removed:              {rows_before_cleaning - len(final_df)}")
    print(f"Output file:               {OUTPUT_FILE}")
    print("===========================================\n")


# ---------------------------------------------------------
# 12. SCRIPT ENTRY POINT
# ---------------------------------------------------------

# This condition ensures the pipeline runs only when this
# file is executed directly, not when it is imported elsewhere.
if __name__ == "__main__":
    run_preprocessing()
