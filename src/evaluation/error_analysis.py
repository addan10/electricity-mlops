
"""
Electricity Forecasting Model - Error Analysis

Analyzes prediction errors by:
1. Month
2. Hour of day
3. Weekday
4. Overall prediction bias

Models:
- Granite TTM
- Weekly Seasonal Naive
- Calendar Seasonal Baseline

All analysis uses the same aligned timestamps.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "backtesting"
    / "final_comparison"
    / "all_models_aligned_predictions.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "backtesting"
    / "error_analysis"
)

# Columbus local timezone.
LOCAL_TIMEZONE = "America/New_York"

# Model prediction columns.
MODEL_COLUMNS = {
    "Granite TTM": "granite_prediction",
    "Weekly Seasonal Naive": "weekly_naive_prediction",
    "Calendar Seasonal Baseline": "calendar_prediction",
}


# ---------------------------------------------------------
# 2. LOAD AND PREPARE DATA
# ---------------------------------------------------------

def load_data():
    """Load aligned predictions and create calendar features."""

    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Prediction file not found: {INPUT_PATH}"
        )

    df = pd.read_csv(INPUT_PATH)

    # Check that all required columns exist.
    required_columns = [
        "timestamp",
        "actual_demand_mw",
        *MODEL_COLUMNS.values(),
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing columns in prediction file: {missing_columns}"
        )

    # Convert timestamps into UTC.
    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True
    )

    # Convert demand and prediction columns to numeric values.
    numeric_columns = [
        "actual_demand_mw",
        *MODEL_COLUMNS.values(),
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    # Remove invalid observations.
    df = df.dropna(
        subset=["timestamp", *numeric_columns]
    ).copy()

    # Convert timestamps to Columbus local time.
    df["local_timestamp"] = (
        df["timestamp"].dt.tz_convert(LOCAL_TIMEZONE)
    )

    # Extract calendar features.
    df["month"] = df["local_timestamp"].dt.month
    df["month_name"] = df["local_timestamp"].dt.month_name()

    df["hour"] = df["local_timestamp"].dt.hour

    df["weekday"] = df["local_timestamp"].dt.day_of_week
    df["weekday_name"] = df["local_timestamp"].dt.day_name()

    # Calculate prediction errors for every model.
    for model_name, prediction_column in MODEL_COLUMNS.items():

        # Create a short, consistent column prefix.
        prefix = {
            "Granite TTM": "granite",
            "Weekly Seasonal Naive": "weekly",
            "Calendar Seasonal Baseline": "calendar",
        }[model_name]

        # Positive signed error means overprediction.
        df[f"{prefix}_error"] = (
            df[prediction_column] - df["actual_demand_mw"]
        )

        # Absolute error measures error magnitude.
        df[f"{prefix}_absolute_error"] = (
            df[f"{prefix}_error"].abs()
        )

        # Percentage error measures error relative to actual demand.
        df[f"{prefix}_percentage_error"] = (
            df[f"{prefix}_absolute_error"]
            / df["actual_demand_mw"].abs().replace(0, np.nan)
        ) * 100

    return df


# ---------------------------------------------------------
# 3. METRICS CALCULATION
# ---------------------------------------------------------

def calculate_metrics(group):
    """Calculate MAE, RMSE, MAPE and prediction bias for one group."""

    actual = group["actual_demand_mw"].to_numpy(dtype=float)

    results = {}

    for model_name in MODEL_COLUMNS:

        prefix = {
            "Granite TTM": "granite",
            "Weekly Seasonal Naive": "weekly",
            "Calendar Seasonal Baseline": "calendar",
        }[model_name]

        predicted = group[
            MODEL_COLUMNS[model_name]
        ].to_numpy(dtype=float)

        errors = predicted - actual

        mae = np.mean(np.abs(errors))
        rmse = np.sqrt(np.mean(errors ** 2))

        # Ignore zero actual values when calculating MAPE.
        nonzero_mask = actual != 0

        mape = np.mean(
            np.abs(errors[nonzero_mask] / actual[nonzero_mask])
        ) * 100

        # Positive bias means the model overpredicts.
        # Negative bias means the model underpredicts.
        bias = np.mean(errors)

        results[f"{prefix}_MAE_MW"] = mae
        results[f"{prefix}_RMSE_MW"] = rmse
        results[f"{prefix}_MAPE_percent"] = mape
        results[f"{prefix}_Bias_MW"] = bias

    return pd.Series(results)


# ---------------------------------------------------------
# 4. MONTH-WISE ERROR ANALYSIS
# ---------------------------------------------------------

def analyze_by_month(df):
    """Calculate model performance separately for each month."""

    monthly = (
        df.groupby(["month", "month_name"], sort=True)
        .apply(calculate_metrics, include_groups=False)
        .reset_index()
    )

    return monthly


# ---------------------------------------------------------
# 5. HOUR-WISE ERROR ANALYSIS
# ---------------------------------------------------------

def analyze_by_hour(df):
    """Calculate model performance separately for each hour."""

    hourly = (
        df.groupby("hour", sort=True)
        .apply(calculate_metrics, include_groups=False)
        .reset_index()
    )

    return hourly


# ---------------------------------------------------------
# 6. WEEKDAY-WISE ERROR ANALYSIS
# ---------------------------------------------------------

def analyze_by_weekday(df):
    """Calculate model performance separately for each weekday."""

    weekday = (
        df.groupby(
            ["weekday", "weekday_name"],
            sort=True
        )
        .apply(calculate_metrics, include_groups=False)
        .reset_index()
    )

    return weekday


# ---------------------------------------------------------
# 7. OVERALL MODEL PERFORMANCE
# ---------------------------------------------------------

def analyze_overall(df):
    """Calculate overall metrics for each model."""

    overall_metrics = calculate_metrics(df)

    results = []

    for model_name in MODEL_COLUMNS:

        prefix = {
            "Granite TTM": "granite",
            "Weekly Seasonal Naive": "weekly",
            "Calendar Seasonal Baseline": "calendar",
        }[model_name]

        results.append(
            {
                "model": model_name,
                "MAE_MW": overall_metrics[f"{prefix}_MAE_MW"],
                "RMSE_MW": overall_metrics[f"{prefix}_RMSE_MW"],
                "MAPE_percent": overall_metrics[
                    f"{prefix}_MAPE_percent"
                ],
                "Bias_MW": overall_metrics[f"{prefix}_Bias_MW"],
            }
        )

    return pd.DataFrame(results)


# ---------------------------------------------------------
# 8. CREATE ERROR ANALYSIS CHARTS
# ---------------------------------------------------------

def create_charts(monthly, hourly, weekday):
    """Generate charts showing Granite's error patterns."""

    # Chart 1: Granite MAE by month.
    plt.figure(figsize=(11, 5))

    plt.bar(
        monthly["month_name"],
        monthly["granite_MAE_MW"]
    )

    plt.title("Granite TTM - MAE by Month")
    plt.xlabel("Month")
    plt.ylabel("MAE (MW)")
    plt.xticks(rotation=45)
    plt.tight_layout()

    plt.savefig(
        OUTPUT_DIR / "granite_monthly_mae.png",
        dpi=150
    )

    plt.close()

    # Chart 2: Granite MAE by hour.
    plt.figure(figsize=(11, 5))

    plt.plot(
        hourly["hour"],
        hourly["granite_MAE_MW"],
        marker="o"
    )

    plt.title("Granite TTM - MAE by Hour")
    plt.xlabel("Hour of Day (Local Time)")
    plt.ylabel("MAE (MW)")
    plt.xticks(range(0, 24))
    plt.grid(True)
    plt.tight_layout()

    plt.savefig(
        OUTPUT_DIR / "granite_hourly_mae.png",
        dpi=150
    )

    plt.close()

    # Chart 3: Granite MAE by weekday.
    plt.figure(figsize=(10, 5))

    plt.bar(
        weekday["weekday_name"],
        weekday["granite_MAE_MW"]
    )

    plt.title("Granite TTM - MAE by Weekday")
    plt.xlabel("Weekday")
    plt.ylabel("MAE (MW)")
    plt.xticks(rotation=30)
    plt.tight_layout()

    plt.savefig(
        OUTPUT_DIR / "granite_weekday_mae.png",
        dpi=150
    )

    plt.close()


# ---------------------------------------------------------
# 9. SAVE ANALYSIS RESULTS
# ---------------------------------------------------------

def save_results(df, monthly, hourly, weekday, overall):
    """Save all error analysis tables as CSV files."""

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Save the complete dataset with calculated errors.
    df.to_csv(
        OUTPUT_DIR / "predictions_with_errors.csv",
        index=False
    )

    # Save month-wise results.
    monthly.to_csv(
        OUTPUT_DIR / "monthly_error_analysis.csv",
        index=False
    )

    # Save hour-wise results.
    hourly.to_csv(
        OUTPUT_DIR / "hourly_error_analysis.csv",
        index=False
    )

    # Save weekday-wise results.
    weekday.to_csv(
        OUTPUT_DIR / "weekday_error_analysis.csv",
        index=False
    )

    # Save overall results.
    overall.to_csv(
        OUTPUT_DIR / "overall_error_analysis.csv",
        index=False
    )


# ---------------------------------------------------------
# 10. MAIN EXECUTION
# ---------------------------------------------------------

def main():
    """Run the complete error analysis pipeline."""

    print("\nLoading aligned model predictions...")

    df = load_data()

    # Create output directory before saving charts.
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print(f"Total observations: {len(df):,}")

    print(
        f"Evaluation starts: {df['timestamp'].min()}"
    )

    print(
        f"Evaluation ends:   {df['timestamp'].max()}"
    )

    # Calculate overall performance.
    print("\nCalculating overall model performance...")

    overall = analyze_overall(df)

    # Analyze errors by month.
    print("Analyzing monthly errors...")

    monthly = analyze_by_month(df)

    # Analyze errors by hour.
    print("Analyzing hourly errors...")

    hourly = analyze_by_hour(df)

    # Analyze errors by weekday.
    print("Analyzing weekday errors...")

    weekday = analyze_by_weekday(df)

    # Generate charts.
    print("\nGenerating error analysis charts...")

    create_charts(
        monthly,
        hourly,
        weekday
    )

    # Save all outputs.
    save_results(
        df,
        monthly,
        hourly,
        weekday,
        overall
    )

    # Display results.
    print("\n" + "=" * 65)
    print("OVERALL MODEL ERROR ANALYSIS")
    print("=" * 65)

    print(
        overall.to_string(
            index=False,
            float_format=lambda value: f"{value:.2f}"
        )
    )

    print("\n" + "=" * 65)
    print("GRANITE TTM - MONTHLY MAE")
    print("=" * 65)

    print(
        monthly[
            ["month_name", "granite_MAE_MW", "granite_Bias_MW"]
        ].to_string(
            index=False,
            float_format=lambda value: f"{value:.2f}"
        )
    )

    print("\n" + "=" * 65)
    print("GRANITE TTM - HOURLY MAE")
    print("=" * 65)

    print(
        hourly[
            ["hour", "granite_MAE_MW", "granite_Bias_MW"]
        ].to_string(
            index=False,
            float_format=lambda value: f"{value:.2f}"
        )
    )

    print("\n" + "=" * 65)
    print("GRANITE TTM - WEEKDAY MAE")
    print("=" * 65)

    print(
        weekday[
            ["weekday_name", "granite_MAE_MW", "granite_Bias_MW"]
        ].to_string(
            index=False,
            float_format=lambda value: f"{value:.2f}"
        )
    )

    print("\nAll results saved in:")
    print(OUTPUT_DIR)

    print("\nError analysis completed successfully.")


if __name__ == "__main__":
    main()
 