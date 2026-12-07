
"""
Evaluate the best fine-tuned Granite model on the held-out test set.

Metrics:
    MAE, RMSE and MAPE.

A weekly seasonal naive baseline is also evaluated
on exactly the same forecast windows.
"""

import numpy as np
import torch

from pathlib import Path
from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)


MODEL_PATH = "models/granite-electricity-finetuned"
TEST_PATH = "data/processed/windows/test_windows.npz"

BATCH_SIZE = 4

DEVICE = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)


def calculate_metrics(actual, predicted):
    """Calculate forecasting metrics in MW."""

    error = predicted - actual

    mae = np.mean(np.abs(error))
    rmse = np.sqrt(np.mean(error ** 2))
    mape = np.mean(
        np.abs(error) / np.maximum(np.abs(actual), 1e-8)
    ) * 100

    return {
        "MAE": float(mae),
        "RMSE": float(rmse),
        "MAPE": float(mape),
    }


def main():
    """Load the best checkpoint and evaluate the test windows."""

    print("Loading test dataset...")

    with np.load(TEST_PATH) as data:
        past_values = data["past_values"].copy()
        future_values = data["future_values"].copy()
        actual = data["future_targets"].copy()

    print("Test samples:", len(past_values))

    print("\nLoading fine-tuned model...")

    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        MODEL_PATH,
        local_files_only=True,
    )

    model.to(DEVICE)
    model.eval()

    all_predictions = []

    print("\nRunning test predictions...")

    with torch.inference_mode():

        for start in range(0, len(past_values), BATCH_SIZE):

            end = min(start + BATCH_SIZE, len(past_values))

            past = torch.tensor(
                past_values[start:end],
                dtype=torch.float32,
                device=DEVICE,
            )

            future = torch.tensor(
                future_values[start:end],
                dtype=torch.float32,
                device=DEVICE,
            )

            # Calculate historical context statistics.
            mask = torch.ones_like(past)

            _, loc, scale = model.scaler(past, mask)

            # Normalize future weather using historical statistics.
            normalized_future = model.scaler.transform(
                future,
                loc,
                scale,
            )

            # Future demand is unknown.
            normalized_future[:, :, 0] = 0.0

            output = model(
                past_values=past,
                future_values=normalized_future,
                return_loss=False,
            )

            predictions = output.prediction_outputs.squeeze(-1)

            all_predictions.append(
                predictions.cpu().numpy()
            )

    predicted = np.concatenate(all_predictions, axis=0)

    # Weekly seasonal naive:
    # Use the corresponding hours from one week earlier.
    weekly_naive = past_values[:, -168:-138, 0]

    model_metrics = calculate_metrics(actual, predicted)
    naive_metrics = calculate_metrics(actual, weekly_naive)

    print("\n========== TEST RESULTS ==========")

    print("\nFine-tuned Granite:")
    for name, value in model_metrics.items():
        print(f"{name}: {value:.4f}")

    print("\nWeekly seasonal naive:")
    for name, value in naive_metrics.items():
        print(f"{name}: {value:.4f}")

    skill = (
        1 - model_metrics["MAE"] / naive_metrics["MAE"]
    ) * 100

    print(f"\nMAE skill vs weekly naive: {skill:.2f}%")

    print("\nEvaluation completed.")


if __name__ == "__main__":
    main()
