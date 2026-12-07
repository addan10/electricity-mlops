
"""
Electricity Demand Feature Engineering

This module creates calendar and cyclical features from
the cleaned electricity and weather dataset.

Important:
- Original cleaned data is never modified.
- UTC timestamps are converted to Columbus local time
  before calendar features are generated.
- Target demand is not used to calculate future features.
- No artificial target values are created.
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

# Find the root directory of the project.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Input dataset created by preprocessing.
INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "LOS ALAMOS_cleaned.csv"
)

# Output dataset containing engineered features.
OUTPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "LOS ALAMOS_features.csv"
)

# Columbus, Ohio follows the US Eastern timezone.
LOCAL_TIMEZONE = "America/New_York"

# Timestamp and target column names.
TIMESTAMP_COLUMN = "UTC Time at End of Hour"
TARGET_COLUMN = "Demand (MW)"

# Weather features.
WEATHER_COLUMNS = [
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]


# ---------------------------------------------------------
# 2. LOGGING
# ---------------------------------------------------------

# Configure readable terminal logs.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 3. LOAD CLEANED DATA
# ---------------------------------------------------------

def load_cleaned_data():
    """
    Load the cleaned electricity dataset.

    The input dataset must already have passed the
    preprocessing and basic data quality checks.
    """

    logger.info("Loading cleaned dataset...")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input dataset not found: {INPUT_FILE}"
        )

    # Read the cleaned CSV.
    df = pd.read_csv(INPUT_FILE)

    # Required columns for feature engineering.
    required_columns = [
        TIMESTAMP_COLUMN,
        TARGET_COLUMN,
        *WEATHER_COLUMNS,
    ]

    # Check for missing columns.
    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # Convert timestamps into timezone-aware UTC datetime.
    df[TIMESTAMP_COLUMN] = pd.to_datetime(
        df[TIMESTAMP_COLUMN],
        utc=True,
        errors="coerce",
    )

    # Ensure chronological ordering.
    df = df.sort_values(
        TIMESTAMP_COLUMN
    ).reset_index(drop=True)

    # Stop if invalid timestamps exist.
    if df[TIMESTAMP_COLUMN].isna().any():
        raise ValueError(
            "Invalid timestamps found in cleaned dataset."
        )

    logger.info("Loaded %s records.", len(df))

    return df


# ---------------------------------------------------------
# 4. CREATE LOCAL TIME FEATURES
# ---------------------------------------------------------

def create_local_time_features(df):
    """
    Convert UTC timestamps into Columbus local time.

    Local time is important because electricity demand
    follows human activity, local working hours, and seasons.

    UTC remains the original reference timestamp.
    """

    logger.info("Creating local time features...")

    df = df.copy()

    # Convert UTC timestamps into Columbus local time.
    local_time = (
        df[TIMESTAMP_COLUMN]
        .dt.tz_convert(LOCAL_TIMEZONE)
    )

    # Extract calendar components from local time.
    df["local_hour"] = local_time.dt.hour

    df["day_of_week"] = local_time.dt.day_of_week

    df["day_of_month"] = local_time.dt.day

    df["month"] = local_time.dt.month

    df["year"] = local_time.dt.year

    # Monday = 0, Sunday = 6.
    df["is_weekend"] = (
        df["day_of_week"] >= 5
    ).astype(int)

    # Extract day of year.
    df["day_of_year"] = local_time.dt.day_of_year

    return df


# ---------------------------------------------------------
# 5. CREATE CYCLICAL FEATURES
# ---------------------------------------------------------

def create_cyclical_features(df):
    """
    Convert periodic calendar values into sine and cosine.

    Why?

    Hour 23 and hour 0 are next to each other in real life.
    But numerically, 23 and 0 look far apart.

    Sine and cosine encode this circular relationship.
    """

    logger.info("Creating cyclical calendar features...")

    df = df.copy()

    # Hour repeats every 24 hours.
    df["hour_sin"] = np.sin(
        2 * np.pi * df["local_hour"] / 24
    )

    df["hour_cos"] = np.cos(
        2 * np.pi * df["local_hour"] / 24
    )

    # Weekday repeats every 7 days.
    df["day_sin"] = np.sin(
        2 * np.pi * df["day_of_week"] / 7
    )

    df["day_cos"] = np.cos(
        2 * np.pi * df["day_of_week"] / 7
    )

    # Month repeats every 12 months.
    df["month_sin"] = np.sin(
        2 * np.pi * (df["month"] - 1) / 12
    )

    df["month_cos"] = np.cos(
        2 * np.pi * (df["month"] - 1) / 12
    )

    # Annual cycle based on local day of year.
    # 366 is used so leap-year dates remain representable.
    df["year_day_sin"] = np.sin(
        2 * np.pi * (df["day_of_year"] - 1) / 366
    )

    df["year_day_cos"] = np.cos(
        2 * np.pi * (df["day_of_year"] - 1) / 366
    )

    return df


# ---------------------------------------------------------
# 6. CREATE SEASONAL FEATURES
# ---------------------------------------------------------

def create_seasonal_features(df):
    """
    Create simple season indicators.

    These indicators help the model distinguish broad
    seasonal demand patterns.
    """

    logger.info("Creating seasonal features...")

    df = df.copy()

    # Summer: June, July, August.
    df["is_summer"] = (
        df["month"].isin([6, 7, 8])
    ).astype(int)

    # Winter: December, January, February.
    df["is_winter"] = (
        df["month"].isin([12, 1, 2])
    ).astype(int)

    # Spring: March, April, May.
    df["is_spring"] = (
        df["month"].isin([3, 4, 5])
    ).astype(int)

    # Autumn: September, October, November.
    df["is_autumn"] = (
        df["month"].isin([9, 10, 11])
    ).astype(int)

    return df


# ---------------------------------------------------------
# 7. SELECT FINAL FEATURES
# ---------------------------------------------------------

def select_final_features(df):
    """
    Select the columns required for future model training.

    Keep:
    - UTC timestamp
    - Electricity demand target
    - Weather features
    - Calendar features
    - Cyclical features
    - Seasonal indicators
    """

    logger.info("Selecting final model features...")

    feature_columns = [
        TIMESTAMP_COLUMN,
        TARGET_COLUMN,
        *WEATHER_COLUMNS,

        # Calendar features.
        "local_hour",
        "day_of_week",
        "day_of_month",
        "month",
        "year",
        "day_of_year",
        "is_weekend",

        # Cyclical features.
        "hour_sin",
        "hour_cos",
        "day_sin",
        "day_cos",
        "month_sin",
        "month_cos",
        "year_day_sin",
        "year_day_cos",

        # Seasonal indicators.
        "is_summer",
        "is_winter",
        "is_spring",
        "is_autumn",
    ]

    # Keep only the selected columns.
    df = df[feature_columns].copy()

    # Verify there are no missing feature values.
    if df.isna().any().any():
        missing = df.isna().sum()
        raise ValueError(
            f"Missing values found:\n{missing}"
        )

    return df


# ---------------------------------------------------------
# 8. SAVE ENGINEERED DATASET
# ---------------------------------------------------------

def save_features(df):
    """
    Save the feature-engineered dataset.

    The cleaned input file remains untouched.
    """

    # Create output directory if it does not exist.
    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Save the final feature dataset.
    df.to_csv(
        OUTPUT_FILE,
        index=False,
    )

    logger.info(
        "Feature dataset saved: %s",
        OUTPUT_FILE,
    )


# ---------------------------------------------------------
# 9. MAIN FEATURE ENGINEERING PIPELINE
# ---------------------------------------------------------

def run_feature_engineering():
    """
    Execute all feature engineering operations in order.
    """

    logger.info("Starting feature engineering pipeline...")

    # Step 1: Load cleaned data.
    df = load_cleaned_data()

    original_rows = len(df)

    # Step 2: Create local calendar features.
    df = create_local_time_features(df)

    # Step 3: Create cyclical features.
    df = create_cyclical_features(df)

    # Step 4: Create seasonal indicators.
    df = create_seasonal_features(df)

    # Step 5: Select the final columns.
    df = select_final_features(df)

    # Step 6: Save output.
    save_features(df)

    # Print summary.
    print("\n========== FEATURE ENGINEERING SUMMARY ==========")
    print(f"Input records:       {original_rows}")
    print(f"Output records:      {len(df)}")
    print(f"Total columns:       {len(df.columns)}")
    print(f"Generated features:  {len(df.columns) - 2}")
    print(f"Output file:         {OUTPUT_FILE}")
    print("=================================================\n")

    logger.info("Feature engineering completed successfully.")


# ---------------------------------------------------------
# 10. SCRIPT ENTRY POINT
# ---------------------------------------------------------

# Run the pipeline only when this file is executed directly.
if __name__ == "__main__":
    run_feature_engineering()
