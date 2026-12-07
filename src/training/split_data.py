
"""
Chronological Train / Validation / Test Split

This module divides the feature-engineered electricity
dataset into three chronological subsets.

Train:
    Used to train the forecasting model.

Validation:
    Used to evaluate model configurations and tune
    hyperparameters.

Test:
    Used for final evaluation on unseen historical data.

Important:
- Random splitting is not used.
- The original feature dataset is never modified.
- Records remain in chronological order.
- Scaling will be fitted on training data only later.
- Time-series windows must not cross timestamp gaps.
"""

import json
import logging
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------
# 1. PROJECT PATHS
# ---------------------------------------------------------

# Locate the project root directory.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Input file created by feature engineering.
INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "columbus_features.csv"
)

# Directory for split datasets.
OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "splits"
)

# JSON report containing split details.
REPORT_FILE = (
    PROJECT_ROOT
    / "data"
    / "validation"
    / "split_report.json"
)


# ---------------------------------------------------------
# 2. SPLIT CONFIGURATION
# ---------------------------------------------------------

# Proportions of the dataset.
TRAIN_RATIO = 0.70
VALIDATION_RATIO = 0.15
TEST_RATIO = 0.15

# Timestamp column.
TIMESTAMP_COLUMN = "UTC Time at End of Hour"


# ---------------------------------------------------------
# 3. LOGGING
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 4. LOAD FEATURE DATASET
# ---------------------------------------------------------

def load_feature_data():
    """
    Load the feature-engineered dataset.

    Verify that timestamps are valid, unique, and sorted.
    """

    logger.info("Loading feature-engineered dataset...")

    # Stop if the input file does not exist.
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Feature dataset not found: {INPUT_FILE}"
        )

    # Read the CSV file.
    df = pd.read_csv(INPUT_FILE)

    # Check whether the timestamp column exists.
    if TIMESTAMP_COLUMN not in df.columns:
        raise ValueError(
            f"Required column missing: {TIMESTAMP_COLUMN}"
        )

    # Convert timestamp strings into UTC datetime values.
    df[TIMESTAMP_COLUMN] = pd.to_datetime(
        df[TIMESTAMP_COLUMN],
        utc=True,
        errors="coerce",
    )

    # Invalid timestamps must be resolved before splitting.
    if df[TIMESTAMP_COLUMN].isna().any():
        raise ValueError(
            "Invalid timestamps found in feature dataset."
        )

    # Sort records chronologically.
    df = df.sort_values(
        TIMESTAMP_COLUMN
    ).reset_index(drop=True)

    # Duplicate timestamps make the time series ambiguous.
    if df[TIMESTAMP_COLUMN].duplicated().any():
        raise ValueError(
            "Duplicate timestamps found in feature dataset."
        )

    logger.info(
        "Loaded %s feature records.",
        len(df),
    )

    return df


# ---------------------------------------------------------
# 5. CALCULATE SPLIT BOUNDARIES
# ---------------------------------------------------------

def calculate_split_boundaries(total_records):
    """
    Calculate the row boundaries for each dataset.

    The records are already sorted chronologically.

    Example:
        First 70%  -> Training
        Next 15%   -> Validation
        Remaining -> Testing
    """

    # Calculate the number of training records.
    train_end = int(
        total_records * TRAIN_RATIO
    )

    # Calculate the end of validation records.
    validation_end = int(
        total_records * (
            TRAIN_RATIO + VALIDATION_RATIO
        )
    )

    # Return the two split boundaries.
    return train_end, validation_end


# ---------------------------------------------------------
# 6. SPLIT DATA CHRONOLOGICALLY
# ---------------------------------------------------------

def split_dataset(df):
    """
    Divide the dataset without shuffling records.

    Slicing preserves chronological order.
    """

    logger.info("Splitting dataset chronologically...")

    total_records = len(df)

    # Calculate split boundaries.
    train_end, validation_end = (
        calculate_split_boundaries(total_records)
    )

    # Training receives the oldest records.
    train_df = df.iloc[:train_end].copy()

    # Validation receives the records after training.
    validation_df = df.iloc[
        train_end:validation_end
    ].copy()

    # Testing receives the latest records.
    test_df = df.iloc[
        validation_end:
    ].copy()

    # Verify that no split is empty.
    if (
        train_df.empty
        or validation_df.empty
        or test_df.empty
    ):
        raise ValueError(
            "One or more dataset splits are empty."
        )

    # Verify chronological separation.
    if not (
        train_df[TIMESTAMP_COLUMN].max()
        < validation_df[TIMESTAMP_COLUMN].min()
    ):
        raise ValueError(
            "Training and validation time ranges overlap."
        )

    if not (
        validation_df[TIMESTAMP_COLUMN].max()
        < test_df[TIMESTAMP_COLUMN].min()
    ):
        raise ValueError(
            "Validation and testing time ranges overlap."
        )

    logger.info(
        "Split complete: train=%s, validation=%s, test=%s",
        len(train_df),
        len(validation_df),
        len(test_df),
    )

    return train_df, validation_df, test_df


# ---------------------------------------------------------
# 7. SAVE SPLIT DATASETS
# ---------------------------------------------------------

def save_split_datasets(
    train_df,
    validation_df,
    test_df,
):
    """
    Save all three datasets as separate CSV files.

    Original feature data remains unchanged.
    """

    # Create output directory if it does not exist.
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Save training data.
    train_df.to_csv(
        OUTPUT_DIR / "train.csv",
        index=False,
    )

    # Save validation data.
    validation_df.to_csv(
        OUTPUT_DIR / "validation.csv",
        index=False,
    )

    # Save testing data.
    test_df.to_csv(
        OUTPUT_DIR / "test.csv",
        index=False,
    )

    logger.info("All split datasets saved successfully.")


# ---------------------------------------------------------
# 8. GENERATE SPLIT REPORT
# ---------------------------------------------------------

def generate_split_report(
    original_df,
    train_df,
    validation_df,
    test_df,
):
    """
    Generate a report showing the size and time range
    of each dataset split.
    """

    def get_split_details(split_df):
        """
        Extract basic information for one split.
        """

        return {
            "records": int(len(split_df)),
            "start_timestamp": str(
                split_df[TIMESTAMP_COLUMN].min()
            ),
            "end_timestamp": str(
                split_df[TIMESTAMP_COLUMN].max()
            ),
        }

    # Build the complete report.
    report = {
        "project": "Columbus Electricity Forecasting",
        "method": "Chronological split",
        "random_shuffle": False,
        "ratios": {
            "train": TRAIN_RATIO,
            "validation": VALIDATION_RATIO,
            "test": TEST_RATIO,
        },
        "total_records": int(len(original_df)),
        "splits": {
            "train": get_split_details(train_df),
            "validation": get_split_details(validation_df),
            "test": get_split_details(test_df),
        },
    }

    # Create report directory.
    REPORT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Save JSON report.
    with open(
        REPORT_FILE,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
        )

    logger.info(
        "Split report saved: %s",
        REPORT_FILE,
    )

    return report


# ---------------------------------------------------------
# 9. MAIN SPLITTING PIPELINE
# ---------------------------------------------------------

def run_split_pipeline():
    """
    Execute the complete chronological splitting process.
    """

    logger.info("Starting chronological split pipeline...")

    # Step 1: Load feature dataset.
    df = load_feature_data()

    # Step 2: Split into train, validation, and test.
    train_df, validation_df, test_df = split_dataset(df)

    # Step 3: Save the three datasets.
    save_split_datasets(
        train_df,
        validation_df,
        test_df,
    )

    # Step 4: Generate split report.
    report = generate_split_report(
        df,
        train_df,
        validation_df,
        test_df,
    )

    # Step 5: Print a summary.
    print("\n========== CHRONOLOGICAL SPLIT SUMMARY ==========")

    print(f"Total records: {len(df)}")

    for split_name, details in report["splits"].items():
        print(f"\n{split_name.upper()}")
        print(f"Records: {details['records']}")
        print(f"Start:   {details['start_timestamp']}")
        print(f"End:     {details['end_timestamp']}")

    print("\nOutput directory:", OUTPUT_DIR)
    print("=================================================\n")

    logger.info("Chronological splitting completed successfully.")


# ---------------------------------------------------------
# 10. SCRIPT ENTRY POINT
# ---------------------------------------------------------

# Execute the pipeline only when this file is run directly.
if __name__ == "__main__":
    run_split_pipeline()
