
"""
Calendar Seasonal Baseline for Electricity Demand Forecasting.

This baseline predicts demand using historical averages for similar
calendar conditions. It supports any month and future date range.

The model uses only observations available before the forecast origin.
"""

from pathlib import Path

import numpy as np
import pandas as pd


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = PROJECT_ROOT / "data" / "processed" / "LINCOLN_cleaned.csv"

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "backtesting"
    / "calendar_baseline"
)

# Historical data is stored in UTC.
# We use Columbus local time for calendar-based patterns.
LOCAL_TIMEZONE = "America/New_York"

# Keep the same test start as our earlier chronological split.
TEST_START = pd.Timestamp("2023-08-17 04:00:00", tz="UTC")


# ---------------------------------------------------------
# 2. LOAD HISTORICAL DATA
# ---------------------------------------------------------


def load_data():
    """Load cleaned electricity demand data."""

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Cleaned dataset not found: {DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH)

    # Rename the original timestamp column to a standard name.
    # This keeps the rest of our forecasting pipeline consistent.
    df = df.rename(
        columns={
            "UTC Time at End of Hour": "timestamp"
        }
    )

    # Verify that required columns exist.
    required_columns = ["timestamp", "Demand (MW)"]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # Parse timestamps as UTC.
    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True
    )

    # Ensure demand is numeric.
    df["Demand (MW)"] = pd.to_numeric(
        df["Demand (MW)"],
        errors="coerce"
    )

    # Remove invalid demand observations.
    df = df.dropna(
        subset=["timestamp", "Demand (MW)"]
    )

    # Sort observations chronologically.
    df = df.sort_values("timestamp").reset_index(drop=True)

    # Convert UTC timestamps into Columbus local time.
    df["local_timestamp"] = (
        df["timestamp"].dt.tz_convert(LOCAL_TIMEZONE)
    )

    # Extract calendar features.
    df["month"] = df["local_timestamp"].dt.month
    df["weekday"] = df["local_timestamp"].dt.day_of_week
    df["hour"] = df["local_timestamp"].dt.hour

    return df



# ---------------------------------------------------------
# 3. BUILD HISTORICAL CALENDAR PROFILES
# ---------------------------------------------------------

def build_profiles(training_data):
    """
    Build average demand profiles from historical observations.

    More specific profiles are used first.
    """

    # Average for same month, weekday and hour.
    month_weekday_hour = (
        training_data
        .groupby(["month", "weekday", "hour"])["Demand (MW)"]
        .mean()
    )

    # Average for same month and hour.
    month_hour = (
        training_data
        .groupby(["month", "hour"])["Demand (MW)"]
        .mean()
    )

    # Average for same weekday and hour.
    weekday_hour = (
        training_data
        .groupby(["weekday", "hour"])["Demand (MW)"]
        .mean()
    )

    # Average for same hour across all months.
    hour_profile = (
        training_data
        .groupby("hour")["Demand (MW)"]
        .mean()
    )

    # Overall average demand.
    global_average = training_data["Demand (MW)"].mean()

    return {
        "month_weekday_hour": month_weekday_hour,
        "month_hour": month_hour,
        "weekday_hour": weekday_hour,
        "hour": hour_profile,
        "global_average": global_average,
    }


# ---------------------------------------------------------
# 4. GENERATE CALENDAR-BASED PREDICTIONS
# ---------------------------------------------------------

def predict_demand(future_data, profiles):
    """
    Predict demand for each future timestamp.

    Fallback hierarchy:
    1. Month + weekday + hour
    2. Month + hour
    3. Weekday + hour
    4. Hour
    5. Global average
    """

    predictions = []
    methods = []

    for row in future_data.itertuples():

        month = row.month
        weekday = row.weekday
        hour = row.hour

        # Try the most specific historical pattern first.
        key_1 = (month, weekday, hour)

        if key_1 in profiles["month_weekday_hour"].index:
            prediction = profiles["month_weekday_hour"].loc[key_1]
            method = "month_weekday_hour"

        else:
            key_2 = (month, hour)

            if key_2 in profiles["month_hour"].index:
                prediction = profiles["month_hour"].loc[key_2]
                method = "month_hour"

            else:
                key_3 = (weekday, hour)

                if key_3 in profiles["weekday_hour"].index:
                    prediction = profiles["weekday_hour"].loc[key_3]
                    method = "weekday_hour"

                elif hour in profiles["hour"].index:
                    prediction = profiles["hour"].loc[hour]
                    method = "hour"

                else:
                    prediction = profiles["global_average"]
                    method = "global_average"

        predictions.append(float(prediction))
        methods.append(method)

    result = future_data[["timestamp", "Demand (MW)"]].copy()

    result["baseline_prediction"] = predictions
    result["prediction_method"] = methods

    return result


# ---------------------------------------------------------
# 5. CALCULATE EVALUATION METRICS
# ---------------------------------------------------------

def calculate_metrics(actual, predicted):
    """Calculate MAE, RMSE and MAPE."""

    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    errors = actual - predicted

    mae = np.mean(np.abs(errors))
    rmse = np.sqrt(np.mean(errors ** 2))

    # Avoid division by zero.
    nonzero_mask = actual != 0

    mape = np.mean(
        np.abs(errors[nonzero_mask] / actual[nonzero_mask])
    ) * 100

    return {
        "MAE": float(mae),
        "RMSE": float(rmse),
        "MAPE_percent": float(mape),
    }


# ---------------------------------------------------------
# 6. MAIN EXECUTION
# ---------------------------------------------------------

def main():
    """Run the calendar seasonal baseline backtest."""

    print("\nLoading cleaned electricity data...")

    df = load_data()

    print(f"Total observations: {len(df):,}")
    print(f"Dataset starts: {df['timestamp'].min()}")
    print(f"Dataset ends:   {df['timestamp'].max()}")

    # Separate historical training observations and test observations.
    training_data = df[df["timestamp"] < TEST_START].copy()

    test_data = df[df["timestamp"] >= TEST_START].copy()

    if training_data.empty or test_data.empty:
        raise ValueError(
            "Training or test data is empty. Check TEST_START."
        )

    print("\nTraining period:")
    print(training_data["timestamp"].min())
    print(training_data["timestamp"].max())

    print("\nTesting period:")
    print(test_data["timestamp"].min())
    print(test_data["timestamp"].max())

    # Build calendar profiles using training data only.
    print("\nBuilding historical calendar profiles...")

    profiles = build_profiles(training_data)

    # Generate predictions for the complete test period.
    print("\nGenerating baseline predictions...")

    predictions = predict_demand(
        test_data,
        profiles
    )

    # Calculate evaluation metrics.
    metrics = calculate_metrics(
        predictions["Demand (MW)"],
        predictions["baseline_prediction"]
    )

    # Count which fallback method was used.
    method_counts = (
        predictions["prediction_method"]
        .value_counts()
    )

    # Create output directory.
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Save hourly predictions.
    predictions_path = OUTPUT_DIR / "calendar_baseline_predictions.csv"

    predictions.to_csv(
        predictions_path,
        index=False
    )

    # Save evaluation metrics.
    metrics_path = OUTPUT_DIR / "calendar_baseline_metrics.csv"

    pd.DataFrame([metrics]).to_csv(
        metrics_path,
        index=False
    )

    # Print results.
    print("\n" + "=" * 55)
    print("CALENDAR SEASONAL BASELINE RESULTS")
    print("=" * 55)

    print(f"Training observations: {len(training_data):,}")
    print(f"Testing observations:  {len(test_data):,}")

    print(f"\nMAE:  {metrics['MAE']:.2f} MW")
    print(f"RMSE: {metrics['RMSE']:.2f} MW")
    print(f"MAPE: {metrics['MAPE_percent']:.2f}%")

    print("\nPrediction method usage:")
    print(method_counts.to_string())

    print("\nFirst 10 predictions:")
    print(
        predictions.head(10).to_string(index=False)
    )

    print("\nSaved files:")
    print(predictions_path)
    print(metrics_path)

    print("\nBaseline backtest completed successfully.")


if __name__ == "__main__":
    main()
