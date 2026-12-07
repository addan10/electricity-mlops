
"""
Electricity Forecasting - Data Investigation Module

Purpose:
    Investigate data quality issues identified during validation.

Responsibilities:
    1. Export all statistical demand outliers.
    2. Investigate missing electricity demand.
    3. Identify missing hourly timestamps.
    4. Inspect records around suspicious demand observations.
    5. Generate monthly and yearly missing-data summaries.
    6. Generate a consolidated JSON investigation report.

Important:
    This module does not clean, delete, or modify raw data.
    It only investigates and exports findings.
"""

from pathlib import Path
import json

import numpy as np
import pandas as pd


# ============================================================
# 1. PROJECT CONFIGURATION
# ============================================================

# Automatically identify the project root directory.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Location of original CSV datasets.
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

# Location of investigation reports.
REPORT_DIR = (
    PROJECT_ROOT
    / "data"
    / "validation"
    / "investigation"
)


# ============================================================
# 2. DATA LOADING
# ============================================================

def load_electricity_data() -> pd.DataFrame:
    """
    Load original electricity data.

    Demand values are converted into numeric format.

    Example:
        "2,413" becomes 2413.0.
    """

    # Locate the original electricity CSV.
    file_path = RAW_DATA_DIR / "COLUMBUS.csv"

    # Stop execution if the file does not exist.
    if not file_path.exists():
        raise FileNotFoundError(file_path)

    # Load original electricity data.
    df = pd.read_csv(file_path)

    # Convert demand strings into numeric values.
    # Commas are thousands separators, not decimal separators.
    df["Demand (MW)"] = pd.to_numeric(
        df["Demand (MW)"]
        .astype("string")
        .str.replace(",", "", regex=False)
        .str.strip(),
        errors="coerce"
    )

    # Convert original UTC timestamp into timezone-aware datetime.
    df["timestamp"] = pd.to_datetime(
        df["UTC Time at End of Hour"],
        format="mixed",
        utc=True,
        errors="coerce"
    )

    return df


# ============================================================
# 3. LOAD COMBINED DATASET
# ============================================================

def load_combined_data() -> pd.DataFrame:
    """
    Load electricity and weather combined dataset.

    We use this dataset to investigate missing timestamps
    and inspect weather information around demand anomalies.
    """

    # Locate the combined CSV file.
    file_path = RAW_DATA_DIR / "COLUMBUS_COMBINED.csv"

    # Check file availability.
    if not file_path.exists():
        raise FileNotFoundError(file_path)

    # Read combined dataset.
    df = pd.read_csv(file_path)

    # Convert demand values into numeric format.
    df["Demand (MW)"] = pd.to_numeric(
        df["Demand (MW)"]
        .astype("string")
        .str.replace(",", "", regex=False)
        .str.strip(),
        errors="coerce"
    )

    # Convert UTC timestamps.
    df["timestamp"] = pd.to_datetime(
        df["UTC Time at End of Hour"],
        format="mixed",
        utc=True,
        errors="coerce"
    )

    return df


# ============================================================
# 4. OUTLIER INVESTIGATION
# ============================================================

def investigate_outliers(
    df: pd.DataFrame
) -> tuple[pd.DataFrame, dict]:
    """
    Identify statistical outliers using the 3 * IQR method.

    IQR = Q3 - Q1

    Lower bound = Q1 - 3 * IQR
    Upper bound = Q3 + 3 * IQR

    Returns:
        Complete outlier DataFrame and summary dictionary.

    Important:
        Statistical outliers are not automatically incorrect.
    """

    # Exclude missing demand values from calculations.
    demand = df["Demand (MW)"].dropna()

    # Calculate first and third quartiles.
    q1 = demand.quantile(0.25)
    q3 = demand.quantile(0.75)

    # Calculate interquartile range.
    iqr = q3 - q1

    # Calculate statistical boundaries.
    lower_bound = q1 - (3 * iqr)
    upper_bound = q3 + (3 * iqr)

    # Identify demand values outside these boundaries.
    outliers = df[
        (df["Demand (MW)"] < lower_bound)
        |
        (df["Demand (MW)"] > upper_bound)
    ].copy()

    # Calculate outlier distribution by season.
    seasonal_distribution = (
        outliers["Season"]
        .value_counts(dropna=False)
        .to_dict()
    )

    # Calculate outlier distribution by year.
    yearly_distribution = (
        outliers.groupby(
            pd.to_datetime(
                outliers["Data Date"],
                errors="coerce"
            ).dt.year
        )
        .size()
        .to_dict()
    )

    summary = {
        "method": "3 * IQR",

        "q1": float(q1),
        "q3": float(q3),
        "iqr": float(iqr),

        "lower_bound": float(lower_bound),
        "upper_bound": float(upper_bound),

        "total_outliers": int(len(outliers)),

        "seasonal_distribution": {
            str(key): int(value)
            for key, value in seasonal_distribution.items()
        },

        "yearly_distribution": {
            str(key): int(value)
            for key, value in yearly_distribution.items()
        }
    }

    return outliers, summary


# ============================================================
# 5. MISSING DEMAND INVESTIGATION
# ============================================================

def investigate_missing_demand(
    df: pd.DataFrame
) -> tuple[pd.DataFrame, dict]:
    """
    Investigate missing electricity demand records.

    Generate:
        1. All missing demand records.
        2. Missing records grouped by year.
        3. Missing records grouped by month.
        4. Consecutive missing-value runs.

    This helps identify whether missing data is random
    or concentrated in specific periods.
    """

    # Select rows where electricity demand is missing.
    missing = df[
        df["Demand (MW)"].isna()
    ].copy()

    # Convert date column into datetime.
    missing["parsed_date"] = pd.to_datetime(
        missing["Data Date"],
        errors="coerce"
    )

    # Extract year and month for grouping.
    missing["year"] = missing["parsed_date"].dt.year
    missing["month"] = missing["parsed_date"].dt.month

    # Count missing values for every year.
    yearly = (
        missing.groupby("year")
        .size()
        .to_dict()
    )

    # Count missing values for every year-month combination.
    monthly = (
        missing.groupby(
            ["year", "month"]
        )
        .size()
        .reset_index(name="missing_records")
    )

    # Identify consecutive missing demand records.
    missing = missing.sort_values("timestamp").copy()

    # A new group starts whenever timestamps are not
    # exactly one hour apart.
    time_difference = missing["timestamp"].diff()

    missing["run_id"] = (
        time_difference != pd.Timedelta(hours=1)
    ).cumsum()

    # Summarize each consecutive missing-value run.
    runs = []

    for run_id, group in missing.groupby("run_id"):

        runs.append({
            "start": str(group["timestamp"].min()),
            "end": str(group["timestamp"].max()),
            "records": int(len(group))
        })

    summary = {
        "total_missing_records": int(len(missing)),

        "yearly_distribution": {
            str(key): int(value)
            for key, value in yearly.items()
        },

        "monthly_distribution": [
            {
                "year": int(row["year"]),
                "month": int(row["month"]),
                "missing_records": int(row["missing_records"])
            }
            for _, row in monthly.iterrows()
        ],

        "consecutive_missing_runs": runs
    }

    return missing, summary


# ============================================================
# 6. MISSING TIMESTAMP INVESTIGATION
# ============================================================

def investigate_missing_timestamps(
    df: pd.DataFrame
) -> pd.DataFrame:
    """
    Identify missing hourly timestamps.

    Steps:
        1. Collect valid UTC timestamps.
        2. Generate expected hourly timestamps.
        3. Find timestamps absent from actual data.

    Note:
        These are missing UTC observations.
        Their cause must be investigated separately.
    """

    # Get valid timestamps and remove duplicates.
    actual = (
        df["timestamp"]
        .dropna()
        .drop_duplicates()
        .sort_values()
    )

    # Generate expected hourly timeline.
    expected = pd.date_range(
        start=actual.min(),
        end=actual.max(),
        freq="h"
    )

    # Find timestamps that do not exist in the dataset.
    missing = expected.difference(actual)

    # Create a separate DataFrame for missing timestamps.
    result = pd.DataFrame({
        "timestamp": missing
    })

    return result


# ============================================================
# 7. ANOMALY CONTEXT INVESTIGATION
# ============================================================

def investigate_anomaly_context(
    df: pd.DataFrame,
    outliers: pd.DataFrame,
    limit: int = 10,
    hours_before: int = 3,
    hours_after: int = 3
) -> pd.DataFrame:
    """
    Inspect records before and after suspicious demand readings.

    Example:
        If an anomaly occurs at 14:00,

        We inspect:
            11:00
            12:00
            13:00
            14:00
            15:00
            16:00
            17:00

    By default, inspect the 10 largest outliers.

    This helps determine whether an unusual reading is:
        - An isolated spike.
        - A sustained demand increase.
        - A possible data-entry error.
    """

    # Select the largest demand anomalies.
    suspicious = outliers.nlargest(
        limit,
        "Demand (MW)"
    )

    # Store surrounding observations.
    context_records = []

    # Inspect each suspicious timestamp.
    for _, anomaly in suspicious.iterrows():

        anomaly_time = anomaly["timestamp"]

        # Define investigation window.
        start_time = (
            anomaly_time
            - pd.Timedelta(hours=hours_before)
        )

        end_time = (
            anomaly_time
            + pd.Timedelta(hours=hours_after)
        )

        # Select all records inside the investigation window.
        context = df[
            (df["timestamp"] >= start_time)
            &
            (df["timestamp"] <= end_time)
        ].copy()

        # Add information about the anomaly being investigated.
        context["investigated_anomaly_timestamp"] = (
            anomaly_time
        )

        context["investigated_anomaly_demand_mw"] = (
            anomaly["Demand (MW)"]
        )

        context["hours_from_anomaly"] = (
            (
                context["timestamp"] - anomaly_time
            ).dt.total_seconds() / 3600
        )

        context_records.append(context)

    # Combine all context windows.
    if not context_records:
        return pd.DataFrame()

    return pd.concat(
        context_records,
        ignore_index=True
    )


# ============================================================
# 8. COMBINED DATASET TIMESTAMP GAP CONTEXT
# ============================================================

def investigate_timestamp_context(
    combined: pd.DataFrame,
    missing_timestamps: pd.DataFrame,
    hours_each_side: int = 2
) -> pd.DataFrame:
    """
    Inspect combined dataset records around missing timestamps.

    This helps determine whether missing timestamps are
    isolated gaps or related to daylight-saving transitions.
    """

    context_records = []

    # Investigate every missing timestamp.
    for _, missing_row in missing_timestamps.iterrows():

        missing_time = missing_row["timestamp"]

        # Define surrounding time window.
        start_time = (
            missing_time
            - pd.Timedelta(hours=hours_each_side)
        )

        end_time = (
            missing_time
            + pd.Timedelta(hours=hours_each_side)
        )

        # Select records around the missing timestamp.
        context = combined[
            (combined["timestamp"] >= start_time)
            &
            (combined["timestamp"] <= end_time)
        ].copy()

        # Store the missing timestamp for reference.
        context["investigated_missing_timestamp"] = (
            missing_time
        )

        context_records.append(context)

    # Return an empty DataFrame if there are no gaps.
    if not context_records:
        return pd.DataFrame()

    return pd.concat(
        context_records,
        ignore_index=True
    )


# ============================================================
# 9. JSON SERIALIZATION HELPER
# ============================================================

def make_json_safe(value):
    """
    Convert NumPy and Pandas values into JSON-compatible types.

    JSON does not support NaN or Infinity.

    Therefore:
        NaN -> None
        Infinity -> None
        NumPy integer -> Python integer
        NumPy float -> Python float
    """

    # Handle nested dictionaries.
    if isinstance(value, dict):

        return {
            str(key): make_json_safe(item)
            for key, item in value.items()
        }

    # Handle lists and tuples.
    if isinstance(value, (list, tuple)):

        return [
            make_json_safe(item)
            for item in value
        ]

    # Convert boolean values.
    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    # Convert NumPy integers.
    if isinstance(value, np.integer):
        return int(value)

    # Convert floating-point values.
    if isinstance(value, (float, np.floating)):

        if not np.isfinite(value):
            return None

        return float(value)

    # Convert Pandas timestamps.
    if isinstance(value, pd.Timestamp):
        return str(value)

    return value


# ============================================================
# 10. SAVE INVESTIGATION REPORTS
# ============================================================

def save_csv(
    df: pd.DataFrame,
    file_name: str
) -> None:
    """
    Save an investigation DataFrame as a CSV report.

    Original raw datasets are never modified.
    """

    output_path = REPORT_DIR / file_name

    df.to_csv(
        output_path,
        index=False
    )

    print(f"Saved: {output_path.name}")


# ============================================================
# 11. MAIN INVESTIGATION PIPELINE
# ============================================================

def run_investigation() -> dict:
    """
    Execute the complete investigation workflow.

    Workflow:
        1. Load electricity and combined datasets.
        2. Investigate statistical outliers.
        3. Investigate missing demand.
        4. Identify missing timestamps.
        5. Inspect anomaly context.
        6. Inspect missing timestamp context.
        7. Export CSV and JSON reports.
    """

    print("\nStarting data investigation...\n")

    # Create investigation output directory.
    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Load original electricity data.
    electricity = load_electricity_data()

    # Load combined electricity-weather data.
    combined = load_combined_data()

    # --------------------------------------------------------
    # Investigate demand outliers.
    # --------------------------------------------------------

    outliers, outlier_summary = investigate_outliers(
        electricity
    )

    save_csv(
        outliers,
        "outliers.csv"
    )

    # --------------------------------------------------------
    # Investigate missing electricity demand.
    # --------------------------------------------------------

    missing_demand, missing_summary = (
        investigate_missing_demand(electricity)
    )

    save_csv(
        missing_demand,
        "missing_demand.csv"
    )

    # --------------------------------------------------------
    # Investigate missing hourly timestamps.
    # --------------------------------------------------------

    missing_timestamps = investigate_missing_timestamps(
        combined
    )

    save_csv(
        missing_timestamps,
        "missing_timestamps.csv"
    )

    # --------------------------------------------------------
    # Inspect records around the largest anomalies.
    # --------------------------------------------------------

    anomaly_context = investigate_anomaly_context(
        electricity,
        outliers
    )

    save_csv(
        anomaly_context,
        "anomaly_context.csv"
    )

    # --------------------------------------------------------
    # Inspect records around missing timestamps.
    # --------------------------------------------------------

    timestamp_context = investigate_timestamp_context(
        combined,
        missing_timestamps
    )

    save_csv(
        timestamp_context,
        "timestamp_context.csv"
    )

    # --------------------------------------------------------
    # Generate consolidated investigation report.
    # --------------------------------------------------------

    report = {

        "project": "Electricity Consumption Forecasting",

        "city": "COLUMBUS",

        "outliers": outlier_summary,

        "missing_demand": missing_summary,

        "missing_timestamps": {
            "total": int(len(missing_timestamps)),
            "examples": [
                str(value)
                for value in missing_timestamps["timestamp"]
            ]
        },

        "anomaly_context": {
            "inspected_anomalies": int(
                anomaly_context[
                    "investigated_anomaly_timestamp"
                ].nunique()
            ) if not anomaly_context.empty else 0,

            "hours_before": 3,
            "hours_after": 3
        }
    }

    # Convert Pandas/NumPy values into JSON-safe values.
    safe_report = make_json_safe(report)

    # Save consolidated JSON report.
    report_path = (
        REPORT_DIR / "investigation_report.json"
    )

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
    # Print final investigation summary.
    # --------------------------------------------------------

    print("\n" + "=" * 55)
    print("DATA INVESTIGATION SUMMARY")
    print("=" * 55)

    print(
        "Total outliers:",
        outlier_summary["total_outliers"]
    )

    print(
        "Missing demand:",
        missing_summary["total_missing_records"]
    )

    print(
        "Missing timestamps:",
        len(missing_timestamps)
    )

    print(
        "Consecutive missing demand periods:",
        len(missing_summary["consecutive_missing_runs"])
    )

    print(
        "\nInvestigation report:",
        report_path
    )

    print("\nInvestigation completed successfully.")

    return safe_report


# ============================================================
# 12. APPLICATION ENTRY POINT
# ============================================================

# Execute investigation when this module is run directly.
if __name__ == "__main__":

    run_investigation()
