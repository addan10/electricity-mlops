"""Run inference with the fine-tuned Granite TinyTimeMixer model.

Returns a DataFrame with the point forecast plus (when the model exposes
them) the nine prediction quantiles q10..q90.

torch is imported LAZILY inside predict_demand() so this module is safe
to import even when torch is not installed - tests monkey-patch the
caller so the real inference path is never hit.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

from backend.app.ml.preprocessing import (
    prepare_future_weather,
    prepare_historical_context,
)


if TYPE_CHECKING:
    import torch


logger = logging.getLogger(__name__)


def predict_demand(
    model: Any,
    device: "torch.device",
    history: pd.DataFrame,
    horizon: int = 30,
) -> pd.DataFrame:
    """Forecast demand for `horizon` hours after the latest history point."""
    # Lazy import: torch only loads when we actually run inference.
    import torch

    if not isinstance(horizon, int) or horizon != 30:
        raise ValueError(
            "This Granite checkpoint supports a fixed 30-hour prediction horizon."
        )

    context, last_timestamp = prepare_historical_context(history)
    future_timestamps = pd.date_range(
        start=last_timestamp + pd.Timedelta(hours=1),
        periods=horizon,
        freq="h",
    )
    future_weather = prepare_future_weather(future_timestamps)

    future_values = np.zeros((1, horizon, 7), dtype=np.float32)
    future_values[0, :, 1:] = future_weather

    past_tensor = torch.tensor(
        context[np.newaxis, :, :], dtype=torch.float32, device=device
    )
    future_tensor = torch.tensor(future_values, dtype=torch.float32, device=device)

    mask = torch.ones_like(past_tensor)
    _, loc, scale = model.scaler(past_tensor, mask)
    normalized_future = model.scaler.transform(future_tensor, loc, scale)
    normalized_future[:, :, 0] = 0.0

    with torch.inference_mode():
        output = model(
            past_values=past_tensor,
            future_values=normalized_future,
            return_loss=False,
        )

    predictions = output.prediction_outputs.squeeze(-1).cpu().numpy()[0]
    if len(predictions) != horizon or not np.isfinite(predictions).all():
        raise ValueError("Model returned invalid forecast values.")

    result = pd.DataFrame(
        {
            "timestamp_utc": future_timestamps,
            "predicted_demand_mw": predictions,
        }
    )

    quantile_tensor = None
    for attr in ("quantile_preds", "multi_quantile_outputs", "quantile_outputs"):
        candidate = getattr(output, attr, None)
        if candidate is not None:
            quantile_tensor = candidate
            break

    if quantile_tensor is not None:
        q = quantile_tensor.detach().cpu().numpy()[0]
        if q.ndim == 3:
            q = q[:, 0, :]
        if q.shape[-1] == 9 and q.shape[0] == horizon:
            levels = [10, 20, 30, 40, 50, 60, 70, 80, 90]
            for i, lvl in enumerate(levels):
                result[f"q{lvl}"] = q[:, i]
        else:
            logger.warning(
                "unexpected quantile output shape %s - skipping quantiles",
                q.shape,
            )

    return result
