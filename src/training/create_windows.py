
"""
Create multivariate time-series windows for Granite TTM R3.

Input:
    512 historical hours x 7 channels.

Future:
    30 hours x 7 channels.

Channel order:
    0: Demand (MW)
    1: T2M
    2: T2MDEW
    3: T2MWET
    4: QV2M
    5: RH2M
    6: PRECTOTCORR

Windows never cross timestamp gaps or dataset split boundaries.
"""

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_DIR = PROJECT_ROOT / "data" / "processed" / "splits"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "windows"

REPORT_FILE = (
    PROJECT_ROOT
    / "data"
    / "validation"
    / "multivariate_window_report.json"
)

TIMESTAMP_COLUMN = "UTC Time at End of Hour"

FEATURE_COLUMNS = [
    "Demand (MW)",
    "T2M",
    "T2MDEW",
    "T2MWET",
    "QV2M",
    "RH2M",
    "PRECTOTCORR",
]

TARGET_CHANNEL = 0

CONTEXT_LENGTH = 512
PREDICTION_LENGTH = 30

TRAIN_STRIDE = 24
EVALUATION_STRIDE = 30


# ---------------------------------------------------------
# 2. LOGGING
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 3. LOAD AND VALIDATE DATA
# ---------------------------------------------------------

def load_split(split_name):
    """
    Load a dataset split and validate its timestamps and features.
    """

    file_path = INPUT_DIR / f"{split_name}.csv"

    if not file_path.exists():
        raise FileNotFoundError(f"Missing split: {file_path}")

    df = pd.read_csv(file_path)

    required_columns = [TIMESTAMP_COLUMN] + FEATURE_COLUMNS

    missing = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"{split_name} is missing columns: {missing}"
        )

    df[TIMESTAMP_COLUMN] = pd.to_datetime(
        df[TIMESTAMP_COLUMN],
        utc=True,
        errors="coerce",
    )

    for column in FEATURE_COLUMNS:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    if df[required_columns].isna().any().any():
        raise ValueError(
            f"Missing or invalid values in {split_name}."
        )

    df = df.sort_values(
        TIMESTAMP_COLUMN
    ).reset_index(drop=True)

    if df[TIMESTAMP_COLUMN].duplicated().any():
        raise ValueError(
            f"Duplicate timestamps in {split_name}."
        )

    if not np.isfinite(
        df[FEATURE_COLUMNS].to_numpy(dtype=np.float32)
    ).all():
        raise ValueError(
            f"Infinite values found in {split_name}."
        )

    return df


# ---------------------------------------------------------
# 4. IDENTIFY CONTINUOUS SEGMENTS
# ---------------------------------------------------------

def get_continuous_segments(df):
    """
    Divide data whenever consecutive timestamps are not one hour apart.
    """

    differences = df[TIMESTAMP_COLUMN].diff()

    new_segment = differences != pd.Timedelta(hours=1)
    new_segment.iloc[0] = True

    segment_ids = new_segment.cumsum()

    return [
        segment.reset_index(drop=True)
        for _, segment in df.groupby(segment_ids)
    ]


# ---------------------------------------------------------
# 5. CREATE WINDOWS FOR ONE SEGMENT
# ---------------------------------------------------------

def create_segment_windows(segment, stride):
    """
    Create past and future multivariate windows.

    past_values:
        (512, 7)

    future_values:
        (30, 7)
    """

    values = segment[FEATURE_COLUMNS].to_numpy(
        dtype=np.float32
    )

    timestamps = segment[TIMESTAMP_COLUMN].astype(str).to_numpy()

    required_length = CONTEXT_LENGTH + PREDICTION_LENGTH

    past_windows = []
    future_windows = []

    context_start_times = []
    target_start_times = []
    target_end_times = []

    for start in range(
        0,
        len(values) - required_length + 1,
        stride,
    ):
        context_end = start + CONTEXT_LENGTH
        future_end = context_end + PREDICTION_LENGTH

        # Historical context contains all seven channels.
        past = values[start:context_end]

        # Future contains target labels and known historical weather.
        future = values[context_end:future_end]

        if past.shape != (CONTEXT_LENGTH, len(FEATURE_COLUMNS)):
            raise ValueError("Invalid past window shape.")

        if future.shape != (
            PREDICTION_LENGTH,
            len(FEATURE_COLUMNS),
        ):
            raise ValueError("Invalid future window shape.")

        past_windows.append(past)
        future_windows.append(future)

        context_start_times.append(timestamps[start])
        target_start_times.append(timestamps[context_end])
        target_end_times.append(timestamps[future_end - 1])

    return (
        past_windows,
        future_windows,
        context_start_times,
        target_start_times,
        target_end_times,
    )


# ---------------------------------------------------------
# 6. CREATE WINDOWS FOR A COMPLETE SPLIT
# ---------------------------------------------------------

def create_split_windows(df, split_name, stride):
    """
    Generate multivariate windows without crossing timestamp gaps.
    """

    logger.info("Creating %s windows...", split_name)

    segments = get_continuous_segments(df)

    all_past = []
    all_future = []

    all_context_starts = []
    all_target_starts = []
    all_target_ends = []

    skipped_segments = 0

    required_length = CONTEXT_LENGTH + PREDICTION_LENGTH

    for segment in segments:

        if len(segment) < required_length:
            skipped_segments += 1
            continue

        (
            past,
            future,
            context_starts,
            target_starts,
            target_ends,
        ) = create_segment_windows(segment, stride)

        all_past.extend(past)
        all_future.extend(future)

        all_context_starts.extend(context_starts)
        all_target_starts.extend(target_starts)
        all_target_ends.extend(target_ends)

    if not all_past:
        raise ValueError(
            f"No windows generated for {split_name}."
        )

    # Convert window lists into NumPy arrays.
    past_values = np.stack(all_past).astype(np.float32)
    future_values = np.stack(all_future).astype(np.float32)

    # Extract Demand-only labels for easy evaluation.
    future_targets = future_values[:, :, TARGET_CHANNEL]

    expected_past_shape = (
        len(all_past),
        CONTEXT_LENGTH,
        len(FEATURE_COLUMNS),
    )

    expected_future_shape = (
        len(all_future),
        PREDICTION_LENGTH,
        len(FEATURE_COLUMNS),
    )

    if past_values.shape != expected_past_shape:
        raise ValueError(
            f"Unexpected past shape: {past_values.shape}"
        )

    if future_values.shape != expected_future_shape:
        raise ValueError(
            f"Unexpected future shape: {future_values.shape}"
        )

    if not np.isfinite(past_values).all():
        raise ValueError("Invalid past values.")

    if not np.isfinite(future_values).all():
        raise ValueError("Invalid future values.")

    logger.info(
        "%s: %s windows created.",
        split_name,
        len(past_values),
    )

    return {
        "past_values": past_values,
        "future_values": future_values,
        "future_targets": future_targets,
        "context_start_times": all_context_starts,
        "target_start_times": all_target_starts,
        "target_end_times": all_target_ends,
        "continuous_segments": len(segments),
        "skipped_segments": skipped_segments,
    }


# ---------------------------------------------------------
# 7. SAVE WINDOWS
# ---------------------------------------------------------

def save_windows(split_name, data):
    """
    Save multivariate windows and timestamp metadata in NPZ format.
    """

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / f"{split_name}_windows.npz"

    np.savez_compressed(
        output_file,
        past_values=data["past_values"],
        future_values=data["future_values"],
        future_targets=data["future_targets"],
        context_start_times=np.array(
            data["context_start_times"],
            dtype=str,
        ),
        target_start_times=np.array(
            data["target_start_times"],
            dtype=str,
        ),
        target_end_times=np.array(
            data["target_end_times"],
            dtype=str,
        ),
        feature_columns=np.array(FEATURE_COLUMNS, dtype=str),
    )

    logger.info("Saved: %s", output_file)

    return output_file


# ---------------------------------------------------------
# 8. BUILD REPORT
# ---------------------------------------------------------

def build_report(all_data):
    """
    Save window shapes, counts and feature configuration.
    """

    report = {
        "project": "Columbus Electricity Forecasting",
        "context_length": CONTEXT_LENGTH,
        "prediction_length": PREDICTION_LENGTH,
        "features": FEATURE_COLUMNS,
        "target_channel": TARGET_CHANNEL,
        "splits": {},
    }

    for split_name, data in all_data.items():
        report["splits"][split_name] = {
            "windows": int(len(data["past_values"])),
            "past_shape": list(data["past_values"].shape),
            "future_shape": list(data["future_values"].shape),
            "target_shape": list(data["future_targets"].shape),
            "continuous_segments": data["continuous_segments"],
            "skipped_segments": data["skipped_segments"],
        }

    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(REPORT_FILE, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    return report


# ---------------------------------------------------------
# 9. RUN PIPELINE
# ---------------------------------------------------------

def run_window_pipeline():
    """
    Build training, validation and test windows independently.
    """

    logger.info("Starting multivariate window pipeline.")

    split_configurations = {
        "train": TRAIN_STRIDE,
        "validation": EVALUATION_STRIDE,
        "test": EVALUATION_STRIDE,
    }

    all_data = {}

    for split_name, stride in split_configurations.items():

        df = load_split(split_name)

        data = create_split_windows(
            df,
            split_name,
            stride,
        )

        save_windows(split_name, data)

        all_data[split_name] = data

    report = build_report(all_data)

    print("\n========== MULTIVARIATE WINDOW SUMMARY ==========")

    print("Features:", FEATURE_COLUMNS)
    print("Context length:", CONTEXT_LENGTH)
    print("Prediction length:", PREDICTION_LENGTH)

    for split_name, details in report["splits"].items():
        print(f"\n{split_name.upper()}")
        print("Windows:", details["windows"])
        print("Past shape:", details["past_shape"])
        print("Future shape:", details["future_shape"])
        print("Target shape:", details["target_shape"])

    print("\nOutput directory:", OUTPUT_DIR)
    print("==================================================")

    logger.info("Window pipeline completed successfully.")


if __name__ == "__main__":
    run_window_pipeline()
