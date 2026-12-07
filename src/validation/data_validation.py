
"""
Electricity Forecasting - Data Validation Module

Purpose:
    Validate electricity and weather datasets before preprocessing
    and model training.

Responsibilities:
    1. Check missing values.
    2. Detect duplicate timestamps.
    3. Detect missing hourly intervals.
    4. Detect negative electricity demand.
    5. Detect suspicious demand outliers.
    6. Validate weather feature ranges.
    7. Compare original and combined datasets.
    8. Generate a JSON validation report.

Important:
    This module only identifies data quality issues.
    It does NOT modify or clean the original datasets.
"""

from pathlib import Path
import json
import math

import numpy as np
import pandas as pd


# ============================================================
# 1. PROJECT PATH CONFIGURATION
# ============================================================

# Find project root automatically.
# Current file is inside src/validation/.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Directory containing original CSV files.
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

# Directory where validation reports will be stored.
REPORT_DIR = PROJECT_ROOT / "data" / "validation"


# ============================================================
# 2. DATASET LOADING
# ============================================================


def load_dataset(file_name: str) -> pd.DataFrame:
    """
    Load a CSV dataset and normalize electricity demand.

    Commas in demand values are thousands separators.
    Example: "2,413" must become numeric 2413.0.
    """

    # Construct the CSV file path.
    file_path = RAW_DATA_DIR / file_name

    # Make sure the file exists.
    if not file_path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {file_path}"
        )

    # Load CSV data.
    df = pd.read_csv(file_path)

    # Reject empty datasets.
    if df.empty:
        raise ValueError(
            f"Dataset is empty: {file_name}"
        )

    # Parse electricity demand correctly.
    if "Demand (MW)" in df.columns:

        df["Demand (MW)"] = pd.to_numeric(
            df["Demand (MW)"]
            .astype("string")
            .str.replace(",", "", regex=False)
            .str.strip(),
            errors="coerce"
        )

    # Standardize electricity timestamps to UTC.
    if "UTC Time at End of Hour" in df.columns:

        df["timestamp"] = pd.to_datetime(
            df["UTC Time at End of Hour"],
            format="mixed",
            utc=True,
            errors="coerce"
        )

    return df


# ============================================================
# 3. MISSING VALUE VALIDATION
# ============================================================

def check_missing_values(df: pd.DataFrame) -> dict:
    """
    Identify missing values in every dataset column.

    Missing values are counted separately for each column.

    Returns:
        Dictionary containing columns with missing values.
    """

    # Count missing values column by column.
    missing = df.isna().sum()

    # Only return columns that actually contain missing values.
    return {
        column: int(count)
        for column, count in missing.items()
        if count > 0
    }


# ============================================================
# 4. DUPLICATE TIMESTAMP VALIDATION
# ============================================================

def check_duplicate_timestamps(
    df: pd.DataFrame
) -> dict:
    """
    Identify duplicate timestamps.

    keep=False marks every occurrence of a duplicated
    timestamp, making it easier to investigate duplicates.
    """

    if "timestamp" not in df.columns:
        return {
            "count": 0,
            "records": []
        }

    # Find every row whose timestamp appears more than once.
    duplicates = df[
        df["timestamp"].duplicated(keep=False)
    ]

    # Count duplicate occurrences beyond the first occurrence.
    duplicate_count = df["timestamp"].duplicated().sum()

    return {
        "count": int(duplicate_count),
        "records": [
            str(value)
            for value in duplicates["timestamp"].head(20)
        ]
    }


# ============================================================
# 5. MISSING HOURLY TIMESTAMP VALIDATION
# ============================================================

def check_timestamp_gaps(
    df: pd.DataFrame
) -> dict:
    """
    Detect missing hourly timestamps.

    Example:
        10:00
        11:00
        13:00

    Here 12:00 is missing.

    Important:
        Duplicate timestamps are removed before checking gaps.
        This function uses UTC timestamps.
    """

    # Remove invalid timestamps and duplicate timestamps.
    timestamps = (
        df["timestamp"]
        .dropna()
        .drop_duplicates()
        .sort_values()
    )

    # A dataset with fewer than two timestamps
    # cannot have an identifiable interval gap.
    if len(timestamps) < 2:
        return {
            "missing_hour_count": 0,
            "examples": []
        }

    # Generate the expected hourly timestamp sequence.
    expected = pd.date_range(
        start=timestamps.iloc[0],
        end=timestamps.iloc[-1],
        freq="h"
    )

    # Find timestamps present in the expected sequence
    # but absent from the actual dataset.
    missing = expected.difference(timestamps)

    return {
        "missing_hour_count": int(len(missing)),
        "examples": [
            str(value)
            for value in missing[:20]
        ]
    }


# ============================================================
# 6. NEGATIVE ELECTRICITY DEMAND VALIDATION
# ============================================================

def check_negative_demand(
    df: pd.DataFrame
) -> dict:
    """
    Identify negative electricity demand readings.

    Negative demand is flagged for investigation.
    It is not automatically removed.
    """

    # Convert demand values to numeric.
    # Invalid strings become NaN.
    demand = pd.to_numeric(
        df["Demand (MW)"],
        errors="coerce"
    )

    # Find rows where demand is below zero.
    invalid = df[demand < 0]

    return {
        "count": int(len(invalid)),
        "examples": [
            {
                "timestamp": str(row["timestamp"]),
                "demand_mw": float(row["Demand (MW)"])
            }
            for _, row in invalid.head(20).iterrows()
        ]
    }


# ============================================================
# 7. ELECTRICITY DEMAND OUTLIER DETECTION
# ============================================================

def check_demand_outliers(
    df: pd.DataFrame
) -> dict:
    """
    Detect suspicious electricity demand readings using IQR.

    IQR = Q3 - Q1

    Lower bound = Q1 - (3 * IQR)
    Upper bound = Q3 + (3 * IQR)

    Why 3 * IQR?
        It provides a conservative statistical outlier rule.

    Important:
        An outlier is not necessarily an incorrect observation.
        All flagged records require investigation.
    """

    # Convert demand into numeric values and exclude missing values.
    demand = pd.to_numeric(
        df["Demand (MW)"],
        errors="coerce"
    ).dropna()

    # Handle datasets without valid demand values.
    if demand.empty:
        return {
            "method": "3 * IQR",
            "lower_bound": None,
            "upper_bound": None,
            "count": 0,
            "examples": []
        }

    # Calculate first and third quartiles.
    q1 = demand.quantile(0.25)
    q3 = demand.quantile(0.75)

    # Calculate interquartile range.
    iqr = q3 - q1

    # Calculate statistical outlier boundaries.
    lower_bound = q1 - (3 * iqr)
    upper_bound = q3 + (3 * iqr)

    # Convert demand column once for filtering.
    numeric_demand = pd.to_numeric(
        df["Demand (MW)"],
        errors="coerce"
    )

    # Identify values outside the acceptable statistical range.
    outliers = df[
        (numeric_demand < lower_bound)
        |
        (numeric_demand > upper_bound)
    ]

    return {
        "method": "3 * IQR",
        "lower_bound": float(lower_bound),
        "upper_bound": float(upper_bound),
        "count": int(len(outliers)),
        "examples": [
            {
                "timestamp": str(row["timestamp"]),
                "demand_mw": float(row["Demand (MW)"])
            }
            for _, row in outliers.head(20).iterrows()
        ]
    }


# ============================================================
# 8. WEATHER FEATURE VALIDATION
# ============================================================

def check_weather_values(
    df: pd.DataFrame
) -> dict:
    """
    Validate weather feature ranges.

    These are broad physical plausibility checks,
    not location-specific climatological limits.

    Values outside these limits are flagged for investigation.
    """

    # Define broad acceptable ranges for weather features.
    rules = {
        "T2M": (-90, 60),
        "T2MDEW": (-90, 60),
        "T2MWET": (-90, 60),
        "RH2M": (0, 100),
        "PRECTOTCORR": (0, None),
        "QV2M": (0, None),
    }

    results = {}

    # Validate each available weather feature.
    for column, (minimum, maximum) in rules.items():

        # Skip columns that are not present.
        if column not in df.columns:
            continue

        # Convert feature values into numeric format.
        values = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        # Initially mark no rows as invalid.
        invalid = pd.Series(
            False,
            index=df.index
        )

        # Check lower boundary.
        if minimum is not None:
            invalid |= values < minimum

        # Check upper boundary.
        if maximum is not None:
            invalid |= values > maximum

        results[column] = {
            "invalid_count": int(invalid.sum()),

            "minimum": (
                float(values.min())
                if values.notna().any()
                else None
            ),

            "maximum": (
                float(values.max())
                if values.notna().any()
                else None
            )
        }

    return results


# ============================================================
# 9. ORIGINAL VS COMBINED DATASET COMPARISON
# ============================================================

def compare_datasets(
    electricity: pd.DataFrame,
    combined: pd.DataFrame
) -> dict:
    """
    Compare original electricity data with combined data.

    We compare:
        1. Total record counts.
        2. Timestamps available only in original data.
        3. Timestamps available only in combined data.
        4. Matching timestamps.
        5. Electricity demand differences.

    This helps identify records lost or changed
    during the original dataset merging process.
    """

    # Select only the columns required for comparison.
    original = electricity[
        ["timestamp", "Demand (MW)"]
    ].copy()

    merged = combined[
        ["timestamp", "Demand (MW)"]
    ].copy()

    # Ensure both demand columns have numeric values.
    original["Demand (MW)"] = pd.to_numeric(
        original["Demand (MW)"],
        errors="coerce"
    )

    merged["Demand (MW)"] = pd.to_numeric(
        merged["Demand (MW)"],
        errors="coerce"
    )

    # Merge using an outer join.
    # Outer join preserves records from both datasets.
    comparison = original.merge(
        merged,
        on="timestamp",
        how="outer",
        suffixes=("_original", "_combined"),
        indicator=True
    )

    # Keep timestamps available in both datasets.
    both = comparison[
        comparison["_merge"] == "both"
    ]

    # Compare only records where both demand values exist.
    comparable = both[
        both["Demand (MW)_original"].notna()
        &
        both["Demand (MW)_combined"].notna()
    ]

    # Detect demand values that do not match.
    mismatches = comparable[
        ~np.isclose(
            comparable["Demand (MW)_original"],
            comparable["Demand (MW)_combined"],
            rtol=1e-6,
            atol=1e-6
        )
    ]

    return {
        "original_rows": int(len(original)),
        "combined_rows": int(len(merged)),

        "only_in_original": int(
            (comparison["_merge"] == "left_only").sum()
        ),

        "only_in_combined": int(
            (comparison["_merge"] == "right_only").sum()
        ),

        "matched_timestamps": int(len(both)),
        "comparable_demand_records": int(len(comparable)),
        "demand_mismatches": int(len(mismatches))
    }


# ============================================================
# 10. DATASET VALIDATION ORCHESTRATOR
# ============================================================

def validate_dataset(
    name: str,
    df: pd.DataFrame
) -> dict:
    """
    Execute applicable validation checks for one dataset.

    This function coordinates the individual validation
    functions and collects their results.
    """

    results = {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),

        "missing_values": check_missing_values(df),

        "duplicate_timestamps": (
            check_duplicate_timestamps(df)
        ),

        "timestamp_gaps": (
            check_timestamp_gaps(df)
        )
    }

    # Run electricity-specific checks when demand exists.
    if "Demand (MW)" in df.columns:

        results["negative_demand"] = (
            check_negative_demand(df)
        )

        results["demand_outliers"] = (
            check_demand_outliers(df)
        )

    # Run weather-specific checks when weather features exist.
    if "T2M" in df.columns:

        results["weather_validation"] = (
            check_weather_values(df)
        )

    return results


# ============================================================
# 11. JSON SERIALIZATION HELPER
# ============================================================

def make_json_safe(value):
    """
    Convert Pandas and NumPy values into JSON-compatible values.

    Standard JSON does not support:
        NaN
        Positive Infinity
        Negative Infinity
        NumPy-specific numeric types

    Therefore:
        NaN and Infinity become None (JSON null).
        NumPy integers become Python integers.
        NumPy floats become Python floats.

    Dictionaries and lists are processed recursively.
    """

    # Handle nested dictionaries.
    if isinstance(value, dict):

        return {
            key: make_json_safe(item)
            for key, item in value.items()
        }

    # Handle lists and tuples.
    if isinstance(value, (list, tuple)):

        return [
            make_json_safe(item)
            for item in value
        ]

    # Convert Boolean types before integer types.
    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    # Convert NumPy integer types.
    if isinstance(value, np.integer):
        return int(value)

    # Handle floating-point numbers.
    if isinstance(value, (float, np.floating)):

        # Replace NaN and Infinity with None.
        if not math.isfinite(float(value)):
            return None

        return float(value)

    # Return other values unchanged.
    return value


# ============================================================
# 12. MAIN VALIDATION PIPELINE
# ============================================================

def run_validation() -> dict:
    """
    Execute the complete data validation workflow.

    Workflow:
        1. Load all original datasets.
        2. Validate electricity data.
        3. Validate weather data.
        4. Validate combined data.
        5. Compare electricity and combined datasets.
        6. Generate a JSON report.
    """

    print("\nStarting data validation...\n")

    # --------------------------------------------------------
    # Load original datasets.
    # --------------------------------------------------------

    electricity = load_dataset(
        "COLUMBUS.csv"
    )

    weather = pd.read_csv(
        RAW_DATA_DIR / "COLUMBUS_WEATHER.csv"
    )

    combined = load_dataset(
        "COLUMBUS_COMBINED.csv"
    )

    # --------------------------------------------------------
    # Run individual dataset validation.
    # --------------------------------------------------------

    report = {

        "electricity": validate_dataset(
            "electricity",
            electricity
        ),

        "weather": {

            "rows": int(len(weather)),

            "missing_values": (
                check_missing_values(weather)
            ),

            "weather_validation": (
                check_weather_values(weather)
            )
        },

        "combined": validate_dataset(
            "combined",
            combined
        ),

        # Compare original electricity data against
        # the already merged electricity-weather dataset.
        "consistency": compare_datasets(
            electricity,
            combined
        )
    }

    # --------------------------------------------------------
    # Prepare report directory.
    # --------------------------------------------------------

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    report_path = (
        REPORT_DIR / "data_validation_report.json"
    )

    # --------------------------------------------------------
    # Convert all values to JSON-compatible Python types.
    # --------------------------------------------------------

    safe_report = make_json_safe(report)

    # --------------------------------------------------------
    # Save the final validation report.
    # --------------------------------------------------------

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            safe_report,
            file,
            indent=4,
            allow_nan=False
        )

    # --------------------------------------------------------
    # Print a readable terminal summary.
    # --------------------------------------------------------

    print("Data validation completed successfully.")

    print(f"\nReport saved at: {report_path}")

    for name in ["electricity", "weather", "combined"]:

        print(f"\n{'=' * 50}")
        print(name.upper())
        print(f"{'=' * 50}")

        print(
            "Missing values:",
            report[name]["missing_values"]
        )

        if "timestamp_gaps" in report[name]:

            print(
                "Missing hourly timestamps:",
                report[name]["timestamp_gaps"][
                    "missing_hour_count"
                ]
            )

        if "duplicate_timestamps" in report[name]:

            print(
                "Duplicate timestamps:",
                report[name]["duplicate_timestamps"]["count"]
            )

        if "demand_outliers" in report[name]:

            print(
                "Demand outliers:",
                report[name]["demand_outliers"]["count"]
            )

    # Print original versus combined comparison.
    print(f"\n{'=' * 50}")
    print("DATASET CONSISTENCY")
    print(f"{'=' * 50}")

    print(
        json.dumps(
            safe_report["consistency"],
            indent=4
        )
    )

    return safe_report


# ============================================================
# 13. APPLICATION ENTRY POINT
# ============================================================

# This block runs only when this file is executed directly
# or through: python -m src.validation.data_validation
if __name__ == "__main__":

    run_validation()
