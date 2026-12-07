"""
Inspect prepared training windows and Granite scaling configuration.
"""

import numpy as np

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)

# Inspect all prepared datasets.
for split in ["train", "validation", "test"]:
    path = f"data/processed/windows/{split}_windows.npz"

    print(f"\n========== {split.upper()} WINDOWS ==========")

    with np.load(path) as data:
        for key in data.files:
            array = data[key]

            print(
                f"{key}: shape={array.shape}, "
                f"dtype={array.dtype}"
            )

            if np.issubdtype(array.dtype, np.number):
                print(
                    f"  min={np.nanmin(array):.4f}, "
                    f"max={np.nanmax(array):.4f}, "
                    f"mean={np.nanmean(array):.4f}, "
                    f"std={np.nanstd(array):.4f}"
                )

# Inspect Granite model scaler.
print("\n========== GRANITE SCALER ==========")

model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
    "models/granite-ttm-r3-multivariate",
    local_files_only=True,
)

print("Scaler:", model.scaler)
print("Scaler class:", type(model.scaler).__name__)

print("\nParent config:")
print("num_input_channels:", model.config.num_input_channels)
print("prediction_length:", model.config.prediction_length)
print("prediction_channel_indices:", model.config.prediction_channel_indices)
print("exogenous_channel_indices:", model.config.exogenous_channel_indices)
print("FCM enabled:", model.config.enable_forecast_channel_mixing)

