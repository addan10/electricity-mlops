
"""
Granite TTM R3 Zero-Shot Forecast

Generates the first 30-hour electricity demand forecast
without fine-tuning the pretrained model.

Input:
    Last 512 continuous hourly Demand (MW) observations.

Output:
    Next 30 hourly Demand (MW) predictions.

Important:
    This is an initial inference test, not the final
    April 2025 forecast.
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Previously cleaned electricity dataset.
DATA_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "columbus_cleaned.csv"
)

# Locally downloaded pretrained model.
MODEL_DIR = (
    PROJECT_ROOT
    / "models"
    / "granite-ttm-r3"
)

# Directory for generated forecasts.
OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
)

# Model configuration.
CONTEXT_LENGTH = 512
PREDICTION_LENGTH = 30

# Dataset columns.
TIMESTAMP_COLUMN = "UTC Time at End of Hour"
TARGET_COLUMN = "Demand (MW)"

# CPU inference.
DEVICE = torch.device("cpu")


# ---------------------------------------------------------
# 2. LOGGING
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 3. LOAD HISTORICAL ELECTRICITY DATA
# ---------------------------------------------------------

def load_electricity_data():
    """
    Load cleaned electricity data and validate required columns.
    """

    logger.info("Loading cleaned electricity dataset...")

    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_FILE}"
        )

    df = pd.read_csv(DATA_FILE)

    # Verify required columns.
    required_columns = [
        TIMESTAMP_COLUMN,
        TARGET_COLUMN,
    ]

    for column in required_columns:
        if column not in df.columns:
            raise ValueError(
                f"Required column missing: {column}"
            )

    # Convert timestamp to UTC datetime.
    df[TIMESTAMP_COLUMN] = pd.to_datetime(
        df[TIMESTAMP_COLUMN],
        utc=True,
        errors="coerce",
    )

    # Convert demand into numeric values.
    df[TARGET_COLUMN] = pd.to_numeric(
        df[TARGET_COLUMN],
        errors="coerce",
    )

    # Reject invalid records.
    if df[required_columns].isna().any().any():
        raise ValueError(
            "Missing or invalid timestamp/demand values found."
        )

    # Sort observations chronologically.
    df = df.sort_values(
        TIMESTAMP_COLUMN
    ).reset_index(drop=True)

    # Duplicate timestamps are not allowed.
    if df[TIMESTAMP_COLUMN].duplicated().any():
        raise ValueError(
            "Duplicate timestamps found."
        )

    logger.info(
        "Loaded %s historical records.",
        len(df),
    )

    return df


# ---------------------------------------------------------
# 4. SELECT LAST CONTINUOUS CONTEXT
# ---------------------------------------------------------

def select_last_context(df):
    """
    Select the last 512 consecutive hourly observations.

    The model must not receive a historical window that
    crosses a missing timestamp gap.
    """

    logger.info(
        "Selecting last %s continuous hourly observations...",
        CONTEXT_LENGTH,
    )

    # Calculate time difference between consecutive records.
    time_differences = df[TIMESTAMP_COLUMN].diff()

    # Find the position of the most recent timestamp gap.
    gap_positions = np.flatnonzero(
        (
            time_differences.iloc[1:]
            != pd.Timedelta(hours=1)
        ).to_numpy()
    )

    if len(gap_positions) > 0:
        # A gap at difference index i means the next
        # continuous segment begins at row i + 1.
        last_segment_start = int(gap_positions[-1] + 1)
    else:
        last_segment_start = 0

    # Take the latest continuous segment.
    latest_segment = df.iloc[
        last_segment_start:
    ].copy()

    # Verify enough historical observations exist.
    if len(latest_segment) < CONTEXT_LENGTH:
        raise ValueError(
            "Latest continuous segment contains fewer than "
            f"{CONTEXT_LENGTH} observations."
        )

    # Select the final 512 records.
    context_df = latest_segment.tail(
        CONTEXT_LENGTH
    ).copy()

    # Extract historical demand.
    context_values = context_df[
        TARGET_COLUMN
    ].to_numpy(dtype=np.float32)

    # Verify values.
    if not np.isfinite(context_values).all():
        raise ValueError(
            "Context contains NaN or infinite values."
        )

    # Verify exact hourly frequency.
    context_differences = (
        context_df[TIMESTAMP_COLUMN]
        .diff()
        .dropna()
    )

    if not (
        context_differences == pd.Timedelta(hours=1)
    ).all():
        raise ValueError(
            "Selected context is not continuously hourly."
        )

    logger.info(
        "Selected context from %s to %s.",
        context_df[TIMESTAMP_COLUMN].iloc[0],
        context_df[TIMESTAMP_COLUMN].iloc[-1],
    )

    return context_df, context_values


# ---------------------------------------------------------
# 5. LOAD PRETRAINED GRANITE MODEL
# ---------------------------------------------------------

def load_model():
    """
    Load the verified decomposed Granite TTM R3 checkpoint.

    The checkpoint is loaded from the local directory.
    No new model download is required.
    """

    logger.info("Loading pretrained Granite TTM R3...")

    model, loading_info = (
        TinyTimeMixerForDecomposedPrediction.from_pretrained(
            str(MODEL_DIR),
            local_files_only=True,
            use_safetensors=True,
            output_loading_info=True,
        )
    )

    # Refuse to run if checkpoint weights do not match.
    for key in [
        "missing_keys",
        "unexpected_keys",
        "mismatched_keys",
    ]:
        if loading_info.get(key):
            raise RuntimeError(
                f"Checkpoint loading problem: {key} "
                f"contains {len(loading_info[key])} entries."
            )

    # Verify model context and forecast lengths.
    if model.config.context_length != CONTEXT_LENGTH:
        raise ValueError(
            "Model context length does not match configuration."
        )

    if model.config.prediction_length != PREDICTION_LENGTH:
        raise ValueError(
            "Model prediction length does not match configuration."
        )

    # Move model to CPU and enable evaluation mode.
    model = model.to(DEVICE)
    model.eval()

    logger.info("Granite model loaded successfully.")

    return model


# ---------------------------------------------------------
# 6. GENERATE ZERO-SHOT FORECAST
# ---------------------------------------------------------

def generate_forecast(model, context_values):
    """
    Generate 30 future hourly demand predictions.

    Model input shape:
        [batch_size, context_length, input_channels]

    Expected output shape:
        [batch_size, prediction_length, output_channels]
    """

    logger.info("Preparing model input...")

    # Convert historical observations to a PyTorch tensor.
    # Shape changes from [512] to [1, 512, 1].
    input_tensor = torch.tensor(
        context_values,
        dtype=torch.float32,
        device=DEVICE,
    ).reshape(
        1,
        CONTEXT_LENGTH,
        1,
    )

    logger.info(
        "Model input shape: %s",
        tuple(input_tensor.shape),
    )

    # Disable gradient calculation because this is inference.
    with torch.inference_mode():

        # No future_values are supplied during zero-shot inference.
        outputs = model(
            past_values=input_tensor,
            past_observed_mask=torch.ones_like(
                input_tensor,
                dtype=torch.bool,
            ),
            return_loss=False,
        )

    # Extract point predictions.
    predictions = (
        outputs.prediction_outputs
        .detach()
        .cpu()
        .numpy()
    )

    # Remove batch and channel dimensions.
    predictions = predictions[0, :, 0]

    # Verify output length.
    if len(predictions) != PREDICTION_LENGTH:
        raise ValueError(
            f"Expected {PREDICTION_LENGTH} predictions, "
            f"received {len(predictions)}."
        )

    # Verify numerical values.
    if not np.isfinite(predictions).all():
        raise ValueError(
            "Forecast contains NaN or infinite values."
        )

    logger.info(
        "Generated %s hourly predictions.",
        len(predictions),
    )

    return predictions


# ---------------------------------------------------------
# 7. SAVE FORECAST
# ---------------------------------------------------------

def save_forecast(
    context_df,
    predictions,
):
    """
    Save the forecast as a CSV file.

    Timestamps are generated from the last historical
    timestamp, using one-hour increments.
    """

    logger.info("Preparing forecast output...")

    # Last known historical timestamp.
    last_timestamp = context_df[
        TIMESTAMP_COLUMN
    ].iloc[-1]

    # First forecast timestamp is one hour after history.
    forecast_timestamps = pd.date_range(
        start=last_timestamp + pd.Timedelta(hours=1),
        periods=PREDICTION_LENGTH,
        freq="h",
    )

    # Build forecast DataFrame.
    forecast_df = pd.DataFrame({
        TIMESTAMP_COLUMN: forecast_timestamps,
        "Predicted Demand (MW)": predictions,
    })

    # Create output directory.
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Save CSV.
    output_file = (
        OUTPUT_DIR
        / "granite_zero_shot_30h.csv"
    )

    forecast_df.to_csv(
        output_file,
        index=False,
    )

    logger.info(
        "Forecast saved: %s",
        output_file,
    )

    return forecast_df


# ---------------------------------------------------------
# 8. MAIN PIPELINE
# ---------------------------------------------------------

def run_zero_shot_pipeline():
    """
    Execute the first zero-shot forecasting experiment.
    """

    logger.info(
        "Starting Granite TTM zero-shot forecasting..."
    )

    # Step 1: Load historical electricity data.
    df = load_electricity_data()

    # Step 2: Select the latest 512 continuous observations.
    context_df, context_values = select_last_context(df)

    # Step 3: Load pretrained model.
    model = load_model()

    # Step 4: Generate next 30 hours of predictions.
    predictions = generate_forecast(
        model,
        context_values,
    )

    # Step 5: Save predictions.
    forecast_df = save_forecast(
        context_df,
        predictions,
    )

    # Print forecast summary.
    print("\n========== ZERO-SHOT FORECAST SUMMARY ==========")

    print("Context records:", len(context_values))

    print(
        "Historical context starts:",
        context_df[TIMESTAMP_COLUMN].iloc[0],
    )

    print(
        "Historical context ends:",
        context_df[TIMESTAMP_COLUMN].iloc[-1],
    )

    print("Forecast records:", len(forecast_df))

    print(
        "Forecast starts:",
        forecast_df[TIMESTAMP_COLUMN].iloc[0],
    )

    print(
        "Forecast ends:",
        forecast_df[TIMESTAMP_COLUMN].iloc[-1],
    )

    print(
        "Predicted demand minimum:",
        round(
            forecast_df["Predicted Demand (MW)"].min(),
            2,
        ),
    )

    print(
        "Predicted demand maximum:",
        round(
            forecast_df["Predicted Demand (MW)"].max(),
            2,
        ),
    )

    print(
        "Predicted demand average:",
        round(
            forecast_df["Predicted Demand (MW)"].mean(),
            2,
        ),
    )

    print("\nFirst five predictions:")
    print(forecast_df.head().to_string(index=False))

    print("\nOutput file:", OUTPUT_DIR)
    print("================================================\n")

    logger.info(
        "Zero-shot forecasting completed successfully."
    )


# ---------------------------------------------------------
# 9. SCRIPT ENTRY POINT
# ---------------------------------------------------------

if __name__ == "__main__":
    run_zero_shot_pipeline()
