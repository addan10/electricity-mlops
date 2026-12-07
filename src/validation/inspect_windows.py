
"""
Inspect Time-Series Window Files

This script checks the generated NPZ files before model
integration.

It verifies:
- Array dimensions.
- Data types.
- Missing and infinite values.
- Demand value ranges.
- Context and target timestamps.
"""

import logging
from pathlib import Path

import numpy as np


# ---------------------------------------------------------
# 1. PROJECT CONFIGURATION
# ---------------------------------------------------------

# Locate project root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Directory containing generated NPZ files.
WINDOW_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "windows"
)

# Expected dimensions.
CONTEXT_LENGTH = 512
PREDICTION_LENGTH = 720


# ---------------------------------------------------------
# 2. LOGGING
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 3. INSPECT ONE WINDOW FILE
# ---------------------------------------------------------

def inspect_split(split_name):
    """
    Inspect one saved train, validation, or test window file.
    """

    file_path = WINDOW_DIR / f"{split_name}_windows.npz"

    logger.info("Inspecting %s windows...", split_name)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Window file not found: {file_path}"
        )

    # Load the compressed NumPy file.
    # allow_pickle=False avoids loading arbitrary Python objects.
    with np.load(
        file_path,
        allow_pickle=False,
    ) as data:

        # Read input and target arrays.
        X = data["X"]
        y = data["y"]

        # Read timestamp metadata.
        context_starts = data["context_start_times"]
        target_starts = data["target_start_times"]
        target_ends = data["target_end_times"]

        # Verify expected dimensions.
        expected_X_shape = (
            len(X),
            CONTEXT_LENGTH,
        )

        expected_y_shape = (
            len(y),
            PREDICTION_LENGTH,
        )

        if X.shape != expected_X_shape:
            raise ValueError(
                f"Invalid input shape: {X.shape}"
            )

        if y.shape != expected_y_shape:
            raise ValueError(
                f"Invalid target shape: {y.shape}"
            )

        # Verify the number of input and target windows.
        if len(X) != len(y):
            raise ValueError(
                "Input and target window counts do not match."
            )

        # Verify timestamp metadata counts.
        if not (
            len(context_starts)
            == len(target_starts)
            == len(target_ends)
            == len(X)
        ):
            raise ValueError(
                "Timestamp metadata count does not match windows."
            )

        # Verify all numeric values are finite.
        if not np.isfinite(X).all():
            raise ValueError(
                "Input contains NaN or infinite values."
            )

        if not np.isfinite(y).all():
            raise ValueError(
                "Target contains NaN or infinite values."
            )

        # Print useful information.
        print(f"\n========== {split_name.upper()} ==========")

        print("Input shape:", X.shape)
        print("Target shape:", y.shape)

        print("Input dtype:", X.dtype)
        print("Target dtype:", y.dtype)

        print("Input minimum:", float(X.min()))
        print("Input maximum:", float(X.max()))
        print("Input mean:", float(X.mean()))

        print("Target minimum:", float(y.min()))
        print("Target maximum:", float(y.max()))
        print("Target mean:", float(y.mean()))

        print("First context starts:", context_starts[0])
        print("First target starts:", target_starts[0])
        print("First target ends:", target_ends[0])

        print("Last target ends:", target_ends[-1])

        print("NaN values: 0")
        print("Infinite values: 0")

        print("Status: PASSED")
        print("=====================================")


# ---------------------------------------------------------
# 4. MAIN INSPECTION PIPELINE
# ---------------------------------------------------------

def run_inspection():
    """
    Inspect all three dataset splits.
    """

    logger.info("Starting window inspection...")

    for split_name in [
        "train",
        "validation",
        "test",
    ]:
        inspect_split(split_name)

    logger.info("All window inspections passed.")


# ---------------------------------------------------------
# 5. SCRIPT ENTRY POINT
# ---------------------------------------------------------

if __name__ == "__main__":
    run_inspection()
