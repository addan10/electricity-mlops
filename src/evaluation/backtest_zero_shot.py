
"""
Historical backtesting for IBM Granite TTM R3.

The model receives 512 hours of actual historical demand and predicts
the next 30 hours. We compare those predictions with actual demand.

Important:
- This is a rolling-origin 30-hour evaluation.
- Actual observations update the context between forecast blocks.
- This is NOT a long-horizon recursive forecast.
- Each prediction stores its forecast block, origin and step number.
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
# 1. PROJECT CONFIGURATION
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
)

# Output files.
PREDICTIONS_FILE = OUTPUT_DIR / "granite_backtest_predictions.csv"
SUMMARY_FILE = OUTPUT_DIR / "granite_backtest_summary.json"

# Beginning of our chronological test split.
TEST_START = pd.Timestamp("2023-08-17 04:00:00", tz="UTC")

# Values from the Granite TTM R3 model configuration.
CONTEXT_LENGTH = 512
PREDICTION_LENGTH = 30

# This project currently uses CPU-only PyTorch.
DEVICE = torch.device("cpu")


# ---------------------------------------------------------
# 2. LOGGING CONFIGURATION
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 3. LOAD AND PREPARE HISTORICAL ELECTRICITY DATA
# ---------------------------------------------------------

def load_data():
    """
    Load cleaned electricity data.

    Prepare:
    - UTC timestamps
    - Numeric electricity demand

    Weather columns are not required for this univariate experiment.
    """

    logger.info("Loading cleaned electricity dataset...")

    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Cleaned dataset not found: {DATA_FILE}"
        )

    df = pd.read_csv(DATA_FILE)

    # Verify that the required columns exist.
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
            f"Missing required columns: {missing_columns}"
        )

    # Parse timestamps as UTC-aware datetime values.
    df["UTC Time at End of Hour"] = pd.to_datetime(
        df["UTC Time at End of Hour"],
        utc=True,
        errors="coerce",
    )

    # Convert demand values to numeric.
    # Removing commas handles values such as "2,413".
    df["Demand (MW)"] = pd.to_numeric(
        df["Demand (MW)"]
        .astype("string")
        .str.replace(",", "", regex=False)
        .str.strip(),
        errors="coerce",
    )

    # Remove invalid records.
    df = df.dropna(
        subset=[
            "UTC Time at End of Hour",
            "Demand (MW)",
        ]
    )

    # Sort observations chronologically.
    df = df.sort_values(
        "UTC Time at End of Hour"
    ).reset_index(drop=True)

    # Duplicate timestamps make hourly forecasting windows unreliable.
    if df["UTC Time at End of Hour"].duplicated().any():
        raise ValueError(
            "Duplicate timestamps found in cleaned dataset."
        )

    logger.info("Loaded %s records.", len(df))

    return df


# ---------------------------------------------------------
# 4. IDENTIFY CONTINUOUS HOURLY DATA SEGMENTS
# ---------------------------------------------------------

def get_continuous_segments(df):
    """
    Divide the dataset into continuous hourly segments.

    A new segment starts whenever consecutive timestamps
    are not exactly one hour apart.

    This prevents forecasting windows from crossing missing-hour gaps.
    """

    timestamps = df["UTC Time at End of Hour"]

    # Calculate the difference between consecutive timestamps.
    time_differences = timestamps.diff()

    # True indicates the beginning of a new segment.
    new_segment = time_differences.ne(
        pd.Timedelta(hours=1)
    )

    # The first observation always starts a segment.
    new_segment.iloc[0] = True

    segment_ids = new_segment.cumsum()

    segments = []

    # Process every continuous segment independently.
    for _, segment in df.groupby(segment_ids):

        segment = segment.reset_index(drop=True)

        # A segment must have enough observations for context and forecast.
        if len(segment) >= CONTEXT_LENGTH + PREDICTION_LENGTH:
            segments.append(segment)

    logger.info(
        "Found %s usable continuous hourly segments.",
        len(segments),
    )

    return segments


# ---------------------------------------------------------
# 5. LOAD THE PRETRAINED GRANITE MODEL
# ---------------------------------------------------------

def load_model():
    """
    Load the Granite TTM R3 decomposed prediction architecture.

    This checkpoint must use TinyTimeMixerForDecomposedPrediction.
    """

    logger.info("Loading Granite TTM R3 model...")

    if not MODEL_DIR.exists():
        raise FileNotFoundError(
            f"Model directory not found: {MODEL_DIR}"
        )

    # Load the local pretrained checkpoint.
    model, loading_info = (
        TinyTimeMixerForDecomposedPrediction.from_pretrained(
            str(MODEL_DIR),
            output_loading_info=True,
            local_files_only=True,
        )
    )

    # Check whether all model weights loaded correctly.
    missing_keys = loading_info.get("missing_keys", [])
    unexpected_keys = loading_info.get("unexpected_keys", [])
    mismatched_keys = loading_info.get("mismatched_keys", [])

    if missing_keys or unexpected_keys or mismatched_keys:
        raise RuntimeError(
            "Model checkpoint loading issue detected. "
            f"Missing: {len(missing_keys)}, "
            f"Unexpected: {len(unexpected_keys)}, "
            f"Mismatched: {len(mismatched_keys)}"
        )

    # Move model to CPU and switch to evaluation mode.
    model.to(DEVICE)
    model.eval()

    logger.info("Granite TTM R3 loaded successfully.")

    return model


# ---------------------------------------------------------
# 6. GENERATE ONE 30-HOUR FORECAST
# ---------------------------------------------------------

def predict_next_30_hours(model, context_values):
    """
    Generate 30 predictions using the previous 512 actual observations.

    Expected input:
        context_values: NumPy array with shape (512,)

    Expected output:
        NumPy array with shape (30,)
    """

    if len(context_values) != CONTEXT_LENGTH:
        raise ValueError(
            f"Expected {CONTEXT_LENGTH} context values, "
            f"received {len(context_values)}."
        )

    # Convert historical demand into the model's expected shape:
    # [batch_size, context_length, input_channels]
    input_tensor = torch.tensor(
        context_values,
        dtype=torch.float32,
        device=DEVICE,
    ).reshape(1, CONTEXT_LENGTH, 1)

    # All observations in this context are available.
    observed_mask = torch.ones_like(
        input_tensor,
        dtype=torch.bool,
    )

    # Inference mode avoids calculating gradients and saves memory.
    with torch.inference_mode():
        outputs = model(
            past_values=input_tensor,
            past_observed_mask=observed_mask,
            return_loss=False,
        )

    # Extract the first batch and first input channel predictions.
    predictions = (
        outputs.prediction_outputs
        .detach()
        .cpu()
        .numpy()[0, :, 0]
    )

    # Validate prediction length.
    if len(predictions) != PREDICTION_LENGTH:
        raise ValueError(
            f"Expected {PREDICTION_LENGTH} predictions, "
            f"received {len(predictions)}."
        )

    # Reject invalid model outputs.
    if not np.isfinite(predictions).all():
        raise ValueError(
            "Model generated NaN or infinite predictions."
        )

    return predictions


# ---------------------------------------------------------
# 7. RUN HISTORICAL BACKTESTING
# ---------------------------------------------------------

def run_backtest(model, segments):
    """
    Evaluate the model on historical data after TEST_START.

    For each forecast block:
    1. Take the previous 512 actual observations as context.
    2. Record the forecast origin.
    3. Predict the next 30 hours.
    4. Store each prediction with its forecast step.
    5. Move forward by 30 hours.
    6. Use actual observations for the next context.

    Only complete 30-hour target blocks are evaluated.

    Additional metadata:
    - forecast_block: Unique forecast call number.
    - forecast_origin: Last actual timestamp before forecasting.
    - forecast_step: Prediction position from 1 to 30.
    """

    logger.info("Starting historical backtesting...")

    all_predictions = []

    # Counts forecast calls across all continuous segments.
    total_blocks = 0

    for segment_number, segment in enumerate(segments, start=1):

        timestamps = segment["UTC Time at End of Hour"]

        # Find where the test period begins in this segment.
        # searchsorted keeps timezone-aware timestamp comparisons consistent.
        test_position = int(
            timestamps.searchsorted(TEST_START)
        )

        # We need 512 historical observations before forecasting.
        start_position = max(
            CONTEXT_LENGTH,
            test_position,
        )

        logger.info(
            "Processing segment %s/%s...",
            segment_number,
            len(segments),
        )

        # Move forward in non-overlapping blocks of 30 hours.
        for target_start in range(
            start_position,
            len(segment) - PREDICTION_LENGTH + 1,
            PREDICTION_LENGTH,
        ):

            # Get the 512 actual observations immediately before the target.
            context_start = target_start - CONTEXT_LENGTH

            context_df = segment.iloc[
                context_start:target_start
            ]

            # Get the next 30 actual observations for evaluation.
            target_df = segment.iloc[
                target_start:target_start + PREDICTION_LENGTH
            ]

            # Convert context and target demand into NumPy arrays.
            context_values = context_df[
                "Demand (MW)"
            ].to_numpy(dtype=np.float32)

            actual_values = target_df[
                "Demand (MW)"
            ].to_numpy(dtype=np.float32)

            # -------------------------------------------------
            # Generate forecast metadata
            # -------------------------------------------------

            # Assign a unique number to this forecast call.
            current_block = total_blocks + 1

            # Forecast origin is the last actual observation
            # available before the 30-hour forecast begins.
            forecast_origin = context_df.iloc[-1][
                "UTC Time at End of Hour"
            ]

            # Generate the 30-hour forecast.
            predicted_values = predict_next_30_hours(
                model,
                context_values,
            )

            # Store every prediction separately.
            for index in range(PREDICTION_LENGTH):

                actual = float(actual_values[index])
                predicted = float(predicted_values[index])

                absolute_error = abs(actual - predicted)

                # Calculate percentage error.
                # Avoid division by zero.
                percentage_error = (
                    abs(actual - predicted) / abs(actual) * 100
                    if actual != 0
                    else np.nan
                )

                # Save prediction and its corresponding metadata.
                all_predictions.append(
                    {
                        # Forecast tracking metadata.
                        "forecast_block": current_block,
                        "forecast_origin": forecast_origin,
                        "forecast_step": index + 1,

                        # Actual target timestamp.
                        "timestamp": target_df.iloc[index][
                            "UTC Time at End of Hour"
                        ],

                        # Actual and predicted electricity demand.
                        "actual_demand_mw": actual,
                        "predicted_demand_mw": predicted,

                        # Prediction error measurements.
                        "absolute_error_mw": absolute_error,
                        "percentage_error": percentage_error,
                    }
                )

            # Increase the forecast block counter after completing this call.
            total_blocks += 1

            if total_blocks % 10 == 0:
                logger.info(
                    "Completed %s forecast blocks (%s hours).",
                    total_blocks,
                    total_blocks * PREDICTION_LENGTH,
                )

    if not all_predictions:
        raise RuntimeError(
            "No backtest predictions were generated. "
            "Check the test start date and continuous data segments."
        )

    # Convert all prediction records into a DataFrame.
    results_df = pd.DataFrame(all_predictions)

    logger.info(
        "Backtesting generated %s predictions across %s blocks.",
        len(results_df),
        total_blocks,
    )

    return results_df


# ---------------------------------------------------------
# 8. CALCULATE EVALUATION METRICS
# ---------------------------------------------------------

def calculate_metrics(results_df):
    """
    Calculate standard regression forecasting metrics.

    MAE  = Mean Absolute Error
    RMSE = Root Mean Squared Error
    MAPE = Mean Absolute Percentage Error
    """

    actual = results_df[
        "actual_demand_mw"
    ].to_numpy(dtype=np.float64)

    predicted = results_df[
        "predicted_demand_mw"
    ].to_numpy(dtype=np.float64)

    errors = actual - predicted

    # Mean Absolute Error.
    mae = float(
        np.mean(np.abs(errors))
    )

    # Root Mean Squared Error.
    rmse = float(
        np.sqrt(np.mean(errors ** 2))
    )

    # Ignore zero actual values for MAPE.
    nonzero_mask = actual != 0

    if nonzero_mask.any():
        mape = float(
            np.mean(
                np.abs(
                    errors[nonzero_mask]
                    / actual[nonzero_mask]
                )
            ) * 100
        )
    else:
        mape = None

    # Count unique forecast calls.
    forecast_blocks = int(
        results_df["forecast_block"].nunique()
    )

    return {
        "model": "IBM Granite TTM R3",
        "evaluation_type": "rolling_origin_30_hour_backtest",
        "test_start": TEST_START.isoformat(),
        "context_length_hours": CONTEXT_LENGTH,
        "prediction_length_hours": PREDICTION_LENGTH,
        "forecast_blocks": forecast_blocks,
        "evaluated_hours": int(len(results_df)),
        "evaluation_start": str(results_df["timestamp"].min()),
        "evaluation_end": str(results_df["timestamp"].max()),
        "MAE_MW": mae,
        "RMSE_MW": rmse,
        "MAPE_percent": mape,
    }


# ---------------------------------------------------------
# 9. SAVE PREDICTIONS AND EVALUATION SUMMARY
# ---------------------------------------------------------

def save_results(results_df, metrics):
    """
    Save row-level predictions and aggregate evaluation metrics.

    The prediction CSV includes forecast_block, forecast_origin
    and forecast_step for horizon-level error analysis.
    """

    # Create output directory if it does not exist.
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Save detailed predictions.
    results_df.to_csv(
        PREDICTIONS_FILE,
        index=False,
    )

    # Save overall evaluation metrics.
    with open(
        SUMMARY_FILE,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            metrics,
            file,
            indent=4,
        )

    logger.info(
        "Predictions saved to: %s",
        PREDICTIONS_FILE,
    )

    logger.info(
        "Metrics saved to: %s",
        SUMMARY_FILE,
    )


# ---------------------------------------------------------
# 10. MAIN PIPELINE
# ---------------------------------------------------------

def main():
    """
    Execute the complete historical backtesting pipeline.
    """

    logger.info(
        "Starting Granite TTM R3 historical backtesting pipeline..."
    )

    # Step 1: Load cleaned electricity data.
    df = load_data()

    # Step 2: Identify continuous hourly segments.
    segments = get_continuous_segments(df)

    # Step 3: Load the pretrained Granite model.
    model = load_model()

    # Step 4: Generate historical predictions.
    results_df = run_backtest(
        model,
        segments,
    )

    # Step 5: Calculate overall evaluation metrics.
    metrics = calculate_metrics(
        results_df,
    )

    # Step 6: Save predictions and metrics.
    save_results(
        results_df,
        metrics,
    )

    # Display overall backtesting results.
    print("\n========== GRANITE BACKTEST RESULTS ==========")

    for metric_name, metric_value in metrics.items():
        print(f"{metric_name}: {metric_value}")

    print("\nFirst five prediction comparisons:")

    print(
        results_df.head(5).to_string(index=False)
    )

    print("\nForecast step verification:")

    print(
        sorted(results_df["forecast_step"].unique())
    )

    print("\nForecast block count:")
    print(
        results_df["forecast_block"].nunique()
    )

    print("\n==============================================")

    logger.info(
        "Historical backtesting completed successfully."
    )


if __name__ == "__main__":
    main()
