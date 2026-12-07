
"""
Long-horizon recursive backtesting for IBM Granite TTM R3.

For each historical forecast origin:
1. Take the last 512 actual hourly demand observations.
2. Forecast recursively from July until the end of the following April.
3. Feed model predictions back into its next input context.
4. Compare April predictions with actual April demand.

The model predicts 30 hours per call. The process repeats until
the complete forecast horizon has been generated.

No actual observations after the forecast origin are used as model input.
"""

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction
)


# ---------------------------------------------------------
# 1. Project configuration
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "LINCOLN_cleaned.csv"
)

MODEL_DIR = PROJECT_ROOT / "models" / "granite-ttm-r3"

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "backtesting"
    / "long_horizon"
)

PREDICTIONS_FILE = (
    OUTPUT_DIR / "granite_long_horizon_predictions.csv"
)

SUMMARY_FILE = (
    OUTPUT_DIR / "granite_long_horizon_summary.json"
)

# Columbus uses Eastern Time.
# Dataset timestamps are stored in UTC.
LOCAL_TIMEZONE = "America/New_York"

# Historical April months that can be evaluated.
# Each forecast starts at the end of June in the previous year.
BACKTEST_TARGET_YEARS = [2020, 2021, 2022, 2023, 2024]

# Final blind forecast target.
BLIND_TARGET_YEAR = 2025

# Granite TTM R3 configuration.
CONTEXT_LENGTH = 512
PREDICTION_LENGTH = 30

DEVICE = torch.device("cpu")

# Weekly baseline: repeat the last 168 actual hourly observations.
WEEKLY_PATTERN_HOURS = 168


# ---------------------------------------------------------
# 2. Logging configuration
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 3. Load historical demand data
# ---------------------------------------------------------

def load_data():
    """
    Load cleaned electricity demand and prepare UTC timestamps.

    Only the timestamp and demand columns are needed because
    this experiment uses univariate forecasting.
    """

    logger.info("Loading historical electricity data...")

    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_FILE}"
        )

    df = pd.read_csv(DATA_FILE)

    required_columns = [
        "UTC Time at End of Hour",
        "Demand (MW)",
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    # Convert timestamps to timezone-aware UTC values.
    df["UTC Time at End of Hour"] = pd.to_datetime(
        df["UTC Time at End of Hour"],
        utc=True,
        errors="coerce",
    )

    # Convert demand strings such as "2,413" into numeric values.
    df["Demand (MW)"] = pd.to_numeric(
        df["Demand (MW)"]
        .astype("string")
        .str.replace(",", "", regex=False)
        .str.strip(),
        errors="coerce",
    )

    # Remove invalid records and sort chronologically.
    df = df.dropna(
        subset=[
            "UTC Time at End of Hour",
            "Demand (MW)",
        ]
    )

    df = df.sort_values(
        "UTC Time at End of Hour"
    ).reset_index(drop=True)

    if df["UTC Time at End of Hour"].duplicated().any():
        raise ValueError(
            "Duplicate timestamps found in historical data."
        )

    # Use timestamps as the index for exact hourly lookups.
    demand_series = df.set_index(
        "UTC Time at End of Hour"
    )["Demand (MW)"].sort_index()

    logger.info(
        "Loaded %s historical demand observations.",
        len(demand_series),
    )

    logger.info(
        "Historical data range: %s to %s",
        demand_series.index.min(),
        demand_series.index.max(),
    )

    return demand_series


# ---------------------------------------------------------
# 4. Load the pretrained Granite model
# ---------------------------------------------------------

def load_model():
    """
    Load the correctly configured Granite TTM R3 architecture.

    This checkpoint uses the decomposed prediction architecture.
    """

    logger.info("Loading Granite TTM R3...")

    if not MODEL_DIR.exists():
        raise FileNotFoundError(
            f"Model directory not found: {MODEL_DIR}"
        )

    model, loading_info = (
        TinyTimeMixerForDecomposedPrediction.from_pretrained(
            str(MODEL_DIR),
            output_loading_info=True,
            local_files_only=True,
        )
    )

    # Verify that the checkpoint weights loaded correctly.
    missing_keys = loading_info.get("missing_keys", [])
    unexpected_keys = loading_info.get("unexpected_keys", [])
    mismatched_keys = loading_info.get("mismatched_keys", [])

    if missing_keys or unexpected_keys or mismatched_keys:
        raise RuntimeError(
            "Granite checkpoint loading problem. "
            f"Missing: {len(missing_keys)}, "
            f"Unexpected: {len(unexpected_keys)}, "
            f"Mismatched: {len(mismatched_keys)}"
        )

    model.to(DEVICE)
    model.eval()

    logger.info("Granite TTM R3 loaded successfully.")

    return model


# ---------------------------------------------------------
# 5. Generate one 30-hour prediction
# ---------------------------------------------------------

def predict_next_30_hours(model, context_values):
    """
    Generate the next 30 hours from a context of 512 observations.

    Input shape:
        (512,)

    Model input shape:
        (1, 512, 1)

    Output shape:
        (30,)
    """

    # Prepare the context in the model's expected tensor shape.
    input_tensor = torch.tensor(
        context_values,
        dtype=torch.float32,
        device=DEVICE,
    ).reshape(1, CONTEXT_LENGTH, 1)

    # All values in this context are observed values.
    observed_mask = torch.ones_like(
        input_tensor,
        dtype=torch.bool,
    )

    # Inference mode avoids gradient calculation.
    with torch.inference_mode():
        outputs = model(
            past_values=input_tensor,
            past_observed_mask=observed_mask,
            return_loss=False,
        )

    predictions = (
        outputs.prediction_outputs
        .detach()
        .cpu()
        .numpy()[0, :, 0]
    )

    if len(predictions) != PREDICTION_LENGTH:
        raise ValueError(
            f"Expected {PREDICTION_LENGTH} predictions, "
            f"received {len(predictions)}."
        )

    if not np.isfinite(predictions).all():
        raise ValueError(
            "Model produced NaN or infinite predictions."
        )

    return predictions.astype(np.float64)


# ---------------------------------------------------------
# 6. Prepare forecast dates for one target April
# ---------------------------------------------------------

def get_forecast_dates(target_year):
    """
    Calculate forecast origin and April target timestamps.

    The forecast origin is June 30 at 23:00 local time.
    The first forecast timestamp is July 1 at 00:00 local time.

    April starts at local midnight on April 1 and ends at
    local midnight on May 1, excluding the latter.

    All timestamps are converted to UTC for matching the dataset.
    """

    origin_local = pd.Timestamp(
        year=target_year - 1,
        month=6,
        day=30,
        hour=23,
        tz=LOCAL_TIMEZONE,
    )

    april_start_local = pd.Timestamp(
        year=target_year,
        month=4,
        day=1,
        hour=0,
        tz=LOCAL_TIMEZONE,
    )

    may_start_local = pd.Timestamp(
        year=target_year,
        month=5,
        day=1,
        hour=0,
        tz=LOCAL_TIMEZONE,
    )

    # Convert local boundaries to UTC.
    origin_utc = origin_local.tz_convert("UTC")
    april_start_utc = april_start_local.tz_convert("UTC")
    may_start_utc = may_start_local.tz_convert("UTC")

    # April target timestamps: April 1 00:00 through April 30 23:00.
    april_timestamps = pd.date_range(
        start=april_start_utc,
        end=may_start_utc - pd.Timedelta(hours=1),
        freq="h",
    )

    if len(april_timestamps) != 720:
        raise ValueError(
            f"Expected 720 April hours for {target_year}, "
            f"found {len(april_timestamps)}."
        )

    # Forecast begins one hour after the origin and continues
    # until the final hour of April.
    full_forecast_timestamps = pd.date_range(
        start=origin_utc + pd.Timedelta(hours=1),
        end=april_timestamps[-1],
        freq="h",
    )

    return (
        origin_utc,
        april_timestamps,
        full_forecast_timestamps,
    )


# ---------------------------------------------------------
# 7. Get the initial 512-hour actual context
# ---------------------------------------------------------



def get_initial_context(demand_series, origin_utc):
    """
    Extract 512 consecutive hourly timestamps ending at the origin.

    Missing historical values are imputed using the same hour from
    an earlier week. The function tries 7, 14, 21 and 28 days back.

    Important:
    - Imputation uses only original historical observations.
    - Previously imputed values are never used as source values.
    - If no valid historical source exists, the function stops.
    """

    # Confirm that the forecast origin exists in the historical data.
    if origin_utc not in demand_series.index:
        raise ValueError(
            f"Forecast origin not found: {origin_utc}"
        )

    # Build the exact 512 consecutive hourly timestamps.
    expected_timestamps = pd.date_range(
        end=origin_utc,
        periods=CONTEXT_LENGTH,
        freq="h",
    )

    # Reindex to expose missing hourly observations.
    context_series = demand_series.reindex(
        expected_timestamps
    ).copy()

    # Identify missing values before performing any imputation.
    missing_timestamps = context_series.index[
        context_series.isna()
    ]

    logger.info(
        "Initial context contains %s missing hourly values.",
        len(missing_timestamps),
    )

    # Store how many values were filled by each seasonal lag.
    imputation_counts = {}

    # Try previous weeks in order: 7, 14, 21 and 28 days.
    seasonal_lags = [
        168,
        336,
        504,
        672,
    ]

    for timestamp in missing_timestamps:

        imputed = False

        # Try each historical seasonal lag.
        for lag_hours in seasonal_lags:

            source_timestamp = (
                timestamp - pd.Timedelta(hours=lag_hours)
            )

            # Only read from the original historical series.
            if source_timestamp not in demand_series.index:
                continue

            source_value = demand_series.loc[
                source_timestamp
            ]

            # Ignore unavailable or invalid source values.
            if pd.isna(source_value) or not np.isfinite(source_value):
                continue

            # Fill the missing hour using the historical source.
            context_series.loc[timestamp] = float(source_value)

            imputation_counts[lag_hours] = (
                imputation_counts.get(lag_hours, 0) + 1
            )

            imputed = True
            break

        # Stop if no historical seasonal source is available.
        if not imputed:
            raise ValueError(
                "Could not safely impute missing context value. "
                f"Missing timestamp: {timestamp}. "
                "No valid previous-week source found."
            )

    # Log the imputation details.
    for lag_hours, count in sorted(imputation_counts.items()):
        logger.info(
            "Imputed %s values using a %s-hour historical lag.",
            count,
            lag_hours,
        )

    # Validate that the context has exactly 512 values.
    if len(context_series) != CONTEXT_LENGTH:
        raise ValueError(
            f"Expected {CONTEXT_LENGTH} values, "
            f"received {len(context_series)}."
        )

    # Verify that all values are finite.
    context_values = context_series.to_numpy(
        dtype=np.float64
    )

    if not np.isfinite(context_values).all():
        raise ValueError(
            "Context contains NaN or infinite values."
        )

    # Verify that the timestamps are consecutive hourly timestamps.
    differences = context_series.index.to_series().diff().dropna()

    if not differences.eq(pd.Timedelta(hours=1)).all():
        raise ValueError(
            "Context timestamps are not continuous hourly values."
        )

    logger.info(
        "Valid context prepared: %s to %s (%s hours).",
        context_series.index.min(),
        context_series.index.max(),
        len(context_series),
    )

    return context_values



# ---------------------------------------------------------
# 8. Generate a recursive forecast for one target year
# ---------------------------------------------------------

def forecast_one_year(model, demand_series, target_year):
    """
    Forecast from the end of June until the end of April.

    The model's predictions are fed back into its next context.
    No actual observations after the forecast origin are used.

    The final output includes the complete April forecast.
    """

    logger.info(
        "Starting recursive forecast for April %s...",
        target_year,
    )

    (
        origin_utc,
        april_timestamps,
        forecast_timestamps,
    ) = get_forecast_dates(target_year)

    # Obtain the actual context available at the forecast origin.
    context = get_initial_context(
        demand_series,
        origin_utc,
    )

    logger.info(
        "Forecast origin: %s",
        origin_utc,
    )

    logger.info(
        "Initial context: %s observations.",
        len(context),
    )

    total_forecast_hours = len(forecast_timestamps)

    # Store the full recursive forecast.
    all_predictions = []

    forecast_position = 0
    forecast_calls = 0

    while forecast_position < total_forecast_hours:

        # Predict the next 30 hours.
        predictions = predict_next_30_hours(
            model,
            context,
        )

        # The final model call may predict beyond the required end.
        remaining_hours = (
            total_forecast_hours - forecast_position
        )

        predictions = predictions[:remaining_hours]

        # Save predictions in chronological order.
        all_predictions.extend(
            predictions.tolist()
        )

        # Feed predictions back into the next context.
        # Keep only the latest 512 observations.
        context = np.concatenate(
            [
                context,
                predictions,
            ]
        )[-CONTEXT_LENGTH:]

        forecast_position += len(predictions)
        forecast_calls += 1

        # Log progress every 25 model calls.
        if forecast_calls % 25 == 0:
            logger.info(
                "April %s: completed %s/%s forecast hours.",
                target_year,
                forecast_position,
                total_forecast_hours,
            )

    forecast_values = np.asarray(
        all_predictions,
        dtype=np.float64,
    )

    if len(forecast_values) != total_forecast_hours:
        raise RuntimeError(
            "Recursive forecast length does not match expected horizon."
        )

    # Extract only the April portion for evaluation.
    forecast_lookup = pd.Series(
        forecast_values,
        index=forecast_timestamps,
    )

    april_predictions = forecast_lookup.reindex(
        april_timestamps
    )

    if april_predictions.isna().any():
        raise RuntimeError(
            f"April {target_year} forecast is incomplete."
        )

    # Retrieve actual April demand only for evaluation.
    # These actual values are NOT fed into the model.
    april_actual = demand_series.reindex(
        april_timestamps
    )

    if april_actual.isna().any():
        missing_count = int(april_actual.isna().sum())

        raise ValueError(
            f"April {target_year} has {missing_count} missing "
            "actual demand observations. Cannot evaluate this year."
        )

    # Create a result table for this April.
    results = pd.DataFrame(
        {
            "target_year": target_year,
            "timestamp": april_timestamps,
            "actual_demand_mw": april_actual.to_numpy(),
            "predicted_demand_mw": april_predictions.to_numpy(),
        }
    )

    # The baseline repeats the last actual 168-hour weekly profile.
    # It does not use any observations after the forecast origin.
    weekly_pattern = get_initial_context(
        demand_series,
        origin_utc,
    )[-WEEKLY_PATTERN_HOURS:]

    baseline_values = np.resize(
        weekly_pattern,
        total_forecast_hours,
    )

    baseline_lookup = pd.Series(
        baseline_values,
        index=forecast_timestamps,
    )

    results["weekly_naive_demand_mw"] = (
        baseline_lookup.reindex(april_timestamps).to_numpy()
    )

    logger.info(
        "April %s forecast completed: %s hours, %s model calls.",
        target_year,
        len(results),
        forecast_calls,
    )

    return results


# ---------------------------------------------------------
# 9. Calculate forecasting metrics
# ---------------------------------------------------------

def calculate_metrics(actual, predicted):
    """
    Calculate MAE, RMSE and MAPE.
    """

    actual = np.asarray(
        actual,
        dtype=np.float64,
    )

    predicted = np.asarray(
        predicted,
        dtype=np.float64,
    )

    errors = actual - predicted

    mae = float(
        np.mean(np.abs(errors))
    )

    rmse = float(
        np.sqrt(np.mean(errors ** 2))
    )

    # MAPE is calculated only where actual demand is nonzero.
    nonzero_mask = actual != 0

    mape = (
        float(
            np.mean(
                np.abs(
                    errors[nonzero_mask]
                    / actual[nonzero_mask]
                )
            ) * 100
        )
        if nonzero_mask.any()
        else None
    )

    return {
        "MAE_MW": mae,
        "RMSE_MW": rmse,
        "MAPE_percent": mape,
    }


# ---------------------------------------------------------
# 10. Evaluate all historical April forecasts
# ---------------------------------------------------------

def evaluate_historical_years(all_results):
    """
    Calculate Granite and weekly baseline metrics for each year,
    plus aggregate metrics across all evaluated April hours.
    """

    yearly_summaries = []

    for target_year, year_df in all_results.groupby("target_year"):

        granite_metrics = calculate_metrics(
            year_df["actual_demand_mw"],
            year_df["predicted_demand_mw"],
        )

        baseline_metrics = calculate_metrics(
            year_df["actual_demand_mw"],
            year_df["weekly_naive_demand_mw"],
        )

        # Positive score means Granite has lower MAE.
        baseline_mae = baseline_metrics["MAE_MW"]
        granite_mae = granite_metrics["MAE_MW"]

        skill_score = (
            1 - granite_mae / baseline_mae
            if baseline_mae != 0
            else None
        )

        yearly_summaries.append(
            {
                "target_year": int(target_year),
                "evaluated_hours": int(len(year_df)),
                "granite_ttm_r3": granite_metrics,
                "weekly_naive": baseline_metrics,
                "granite_mae_skill_score": skill_score,
            }
        )

    # Calculate metrics across all historical April observations.
    overall_granite = calculate_metrics(
        all_results["actual_demand_mw"],
        all_results["predicted_demand_mw"],
    )

    overall_baseline = calculate_metrics(
        all_results["actual_demand_mw"],
        all_results["weekly_naive_demand_mw"],
    )

    overall_skill = (
        1 - overall_granite["MAE_MW"] / overall_baseline["MAE_MW"]
        if overall_baseline["MAE_MW"] != 0
        else None
    )

    return {
        "evaluation_type": "recursive_long_horizon_april_backtest",
        "context_length_hours": CONTEXT_LENGTH,
        "prediction_length_per_call_hours": PREDICTION_LENGTH,
        "forecast_origin": "June 30 23:00 America/New_York",
        "forecast_method": "Recursive predictions fed back as next context",
        "evaluated_target_years": BACKTEST_TARGET_YEARS,
        "total_evaluated_hours": int(len(all_results)),
        "granite_ttm_r3_overall": overall_granite,
        "weekly_naive_overall": overall_baseline,
        "overall_granite_mae_skill_score": overall_skill,
        "yearly_results": yearly_summaries,
    }


# ---------------------------------------------------------
# 11. Save predictions and metrics
# ---------------------------------------------------------

def save_results(all_results, summary):
    """
    Save April predictions and the evaluation summary.
    """

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    all_results.to_csv(
        PREDICTIONS_FILE,
        index=False,
    )

    with open(
        SUMMARY_FILE,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            summary,
            file,
            indent=4,
        )

    logger.info(
        "Predictions saved to: %s",
        PREDICTIONS_FILE,
    )

    logger.info(
        "Summary saved to: %s",
        SUMMARY_FILE,
    )


# ---------------------------------------------------------
# 12. Main execution
# ---------------------------------------------------------

def main():
    """
    Execute historical long-horizon recursive backtesting.
    """

    logger.info(
        "Starting long-horizon recursive backtesting..."
    )

    demand_series = load_data()

    model = load_model()

    yearly_results = []

    # Evaluate each historical April month.
    for target_year in BACKTEST_TARGET_YEARS:

        year_results = forecast_one_year(
            model,
            demand_series,
            target_year,
        )

        yearly_results.append(year_results)

        # Save progress after each completed year.
        # This preserves completed results if a later year fails.
        partial_results = pd.concat(
            yearly_results,
            ignore_index=True,
        )

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        partial_results.to_csv(
            PREDICTIONS_FILE,
            index=False,
        )

        logger.info(
            "Saved progress through April %s.",
            target_year,
        )

    # Combine all historical April forecasts.
    all_results = pd.concat(
        yearly_results,
        ignore_index=True,
    )

    summary = evaluate_historical_years(
        all_results
    )

    save_results(
        all_results,
        summary,
    )

    # Print a readable summary.
    print("\n========== LONG-HORIZON BACKTEST ==========")

    for year_result in summary["yearly_results"]:

        print(
            f"\nApril {year_result['target_year']}"
        )

        print(
            "Granite:",
            year_result["granite_ttm_r3"],
        )

        print(
            "Weekly Naive:",
            year_result["weekly_naive"],
        )

        print(
            "Granite MAE skill score:",
            year_result["granite_mae_skill_score"],
        )

    print("\n========== OVERALL RESULTS ==========")

    print(
        "Granite:",
        summary["granite_ttm_r3_overall"],
    )

    print(
        "Weekly Naive:",
        summary["weekly_naive_overall"],
    )

    print(
        "Overall Granite MAE skill score:",
        summary["overall_granite_mae_skill_score"],
    )

    print(
        "Total evaluated hours:",
        summary["total_evaluated_hours"],
    )

    print("=====================================")

    logger.info(
        "Long-horizon recursive backtesting completed."
    )


if __name__ == "__main__":
    main()
