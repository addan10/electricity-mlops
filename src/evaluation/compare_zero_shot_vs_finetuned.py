
"""
Fair comparison of zero-shot and fine-tuned Granite models.

Both models are evaluated on exactly the same held-out test windows.

Models:
    1. Original demand-only Granite (zero-shot)
    2. Fine-tuned multivariate Granite (Demand + Weather)
    3. Weekly seasonal naive baseline

Metrics:
    MAE, RMSE, MAPE

Context: 512 hours
Forecast horizon: 30 hours
"""

import numpy as np
import torch

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

ORIGINAL_MODEL_PATH = "models/granite-ttm-r3"
FINETUNED_MODEL_PATH = "models/granite-electricity-finetuned"

TEST_PATH = "data/processed/windows/test_windows.npz"

BATCH_SIZE = 4

DEVICE = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)


# ---------------------------------------------------------
# Metrics
# ---------------------------------------------------------

def calculate_metrics(actual, predicted):
    """Calculate MAE, RMSE and MAPE."""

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


# ---------------------------------------------------------
# Output extraction
# ---------------------------------------------------------

def extract_predictions(output):
    """Extract point forecasts from the model output."""

    if hasattr(output, "prediction_outputs"):
        predictions = output.prediction_outputs
    else:
        predictions = output[0]

    return predictions.squeeze(-1)


# ---------------------------------------------------------
# Original zero-shot model
# ---------------------------------------------------------

def evaluate_zero_shot(past_values):
    """
    Evaluate the original one-channel Granite model.

    Only historical Demand is provided.
    """

    print("\nLoading original zero-shot Granite...")

    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        ORIGINAL_MODEL_PATH,
        local_files_only=True,
    )

    model.to(DEVICE)
    model.eval()

    predictions_list = []

    with torch.inference_mode():

        for start in range(0, len(past_values), BATCH_SIZE):

            end = min(start + BATCH_SIZE, len(past_values))

            # Original Granite receives Demand only.
            past = torch.tensor(
                past_values[start:end, :, 0:1],
                dtype=torch.float32,
                device=DEVICE,
            )

            output = model(
                past_values=past,
                return_loss=False,
            )

            predictions = extract_predictions(output)

            predictions_list.append(
                predictions.cpu().numpy()
            )

    return np.concatenate(predictions_list, axis=0)


# ---------------------------------------------------------
# Fine-tuned multivariate model
# ---------------------------------------------------------

def evaluate_finetuned(past_values, future_values):
    """
    Evaluate the fine-tuned Demand + Weather model.

    Future weather is normalized using historical context
    statistics. Future Demand is kept unknown.
    """

    print("\nLoading fine-tuned Granite...")

    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        FINETUNED_MODEL_PATH,
        local_files_only=True,
    )

    model.to(DEVICE)
    model.eval()

    predictions_list = []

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

            # Calculate context-specific normalization statistics.
            past_mask = torch.ones_like(past)

            _, loc, scale = model.scaler(
                past,
                past_mask,
            )

            normalized_future = model.scaler.transform(
                future,
                loc,
                scale,
            )

            # Future Demand is not known.
            normalized_future[:, :, 0] = 0.0

            output = model(
                past_values=past,
                future_values=normalized_future,
                return_loss=False,
            )

            predictions = extract_predictions(output)

            predictions_list.append(
                predictions.cpu().numpy()
            )

    return np.concatenate(predictions_list, axis=0)


# ---------------------------------------------------------
# Main comparison
# ---------------------------------------------------------

def main():
    """Run all models on the same test windows."""

    print("Loading test windows...")

    with np.load(TEST_PATH) as data:
        past_values = data["past_values"].copy()
        future_values = data["future_values"].copy()
        actual = data["future_targets"].copy()

    print("Test windows:", len(actual))
    print("Historical context:", past_values.shape[1], "hours")
    print("Forecast horizon:", actual.shape[1], "hours")

    # 1. Original zero-shot Granite.
    zero_shot_predictions = evaluate_zero_shot(
        past_values
    )

    # 2. Fine-tuned multivariate Granite.
    finetuned_predictions = evaluate_finetuned(
        past_values,
        future_values,
    )

    # 3. Weekly seasonal naive baseline.
    weekly_naive_predictions = past_values[
        :, -168:-138, 0
    ]

    # Calculate metrics on identical timestamps.
    results = {
        "Original Granite (Zero-shot)": calculate_metrics(
            actual,
            zero_shot_predictions,
        ),
        "Fine-tuned Granite": calculate_metrics(
            actual,
            finetuned_predictions,
        ),
        "Weekly Seasonal Naive": calculate_metrics(
            actual,
            weekly_naive_predictions,
        ),
    }

    print("\n" + "=" * 72)
    print("FAIR TEST-SET COMPARISON")
    print("=" * 72)

    print(
        f"{'Model':35s}"
        f"{'MAE':>12s}"
        f"{'RMSE':>12s}"
        f"{'MAPE':>12s}"
    )

    print("-" * 72)

    for model_name, metrics in results.items():

        print(
            f"{model_name:35s}"
            f"{metrics['MAE']:12.4f}"
            f"{metrics['RMSE']:12.4f}"
            f"{metrics['MAPE']:11.4f}%"
        )

    # Calculate fine-tuning improvement.
    zero_shot_mae = results[
        "Original Granite (Zero-shot)"
    ]["MAE"]

    finetuned_mae = results[
        "Fine-tuned Granite"
    ]["MAE"]

    improvement = (
        (zero_shot_mae - finetuned_mae)
        / zero_shot_mae
    ) * 100

    print("\n" + "=" * 72)
    print(f"Fine-tuning MAE improvement: {improvement:.2f}%")

    if improvement > 0:
        print("Fine-tuned model performs better than zero-shot.")
    elif improvement < 0:
        print("Zero-shot model performs better than fine-tuned.")
    else:
        print("Both models have equal MAE.")

    print("=" * 72)


if __name__ == "__main__":
    main()
