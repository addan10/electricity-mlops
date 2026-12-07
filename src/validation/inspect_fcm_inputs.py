
"""
Inspect historical and future values entering Granite's FCM.
"""

import torch

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)


def main():
    """Inspect normalized past values and raw future values."""

    model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
        "models/granite-ttm-r3-multivariate",
        local_files_only=True,
    )

    model.eval()

    # One sample with seven channels.
    past_values = torch.randn(1, 512, 7)

    # Replace random values with realistic feature scales.
    past_values[:, :, 0] = (
        torch.randn(1, 512) * 400 + 2000
    )
    past_values[:, :, 1] = (
        torch.randn(1, 512) * 10 + 12
    )
    past_values[:, :, 2] = (
        torch.randn(1, 512) * 8 + 7
    )
    past_values[:, :, 3] = (
        torch.randn(1, 512) * 9 + 9
    )
    past_values[:, :, 4] = (
        torch.randn(1, 512) * 4 + 7
    )
    past_values[:, :, 5] = (
        torch.randn(1, 512) * 15 + 75
    )
    past_values[:, :, 6] = (
        torch.rand(1, 512) * 0.3
    )

    future_values = past_values[:, -30:, :].clone()

    # Calculate the exact scaling used by the parent model.
    past_mask = torch.ones_like(past_values)

    scaled_past, loc, scale = model.scaler(
        past_values,
        past_mask,
    )

    # Normalize future values using the same historical statistics.
    scaled_future = model.scaler.transform(
        future_values,
        loc,
        scale,
    )

    print("\n========== CHANNEL COMPARISON ==========")

    for channel in range(7):
        print(f"\nChannel {channel}")

        print(
            "Historical normalized mean:",
            round(scaled_past[:, :, channel].mean().item(), 4),
        )

        print(
            "Future raw mean:",
            round(future_values[:, :, channel].mean().item(), 4),
        )

        print(
            "Future normalized mean:",
            round(scaled_future[:, :, channel].mean().item(), 4),
        )

    print("\nScaling inspection completed.")


if __name__ == "__main__":
    main()
