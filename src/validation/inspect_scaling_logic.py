"""
Inspect Granite scaler and decomposed forward-pass implementation.
"""

import inspect

from tsfm_public.models.tinytimemixer import (
    TinyTimeMixerForDecomposedPrediction,
)

model = TinyTimeMixerForDecomposedPrediction.from_pretrained(
    "models/granite-ttm-r3-multivariate",
    local_files_only=True,
)

print("\n========== SCALER SOURCE ==========")

print(inspect.getsource(type(model.scaler).forward))

print("\n========== DECOMPOSED FORWARD SOURCE ==========")

source = inspect.getsource(model._forward_decomposed)

# Print relevant lines around scaling and future values.
lines = source.splitlines()

keywords = [
    "self.scaler",
    "scaled_past_values",
    "future_values",
    "trend_forecaster",
    "residual_forecaster",
]

for index, line in enumerate(lines):
    if any(keyword in line for keyword in keywords):
        start = max(0, index - 3)
        end = min(len(lines), index + 5)

        print(f"\n--- Lines {start + 1} to {end} ---")

        for line_number in range(start, end):
            print(f"{line_number + 1}: {lines[line_number]}")

