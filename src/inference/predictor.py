
"""
Generate short-horizon electricity demand forecasts using Granite.
"""

import numpy as np
import pandas as pd
import torch

from src.inference.preprocessing import (
    prepare_historical_context,
    prepare_future_weather,
)


def predict_demand(model, device, history, horizon=30):
    """
    Forecast electricity demand for the requested number of hours.

    Args:
        model: Loaded fine-tuned Granite model.
        device: PyTorch device.
        history: Historical DataFrame.
        horizon: Number of future hourly predictions.

    Returns:
        pandas.DataFrame: Forecast timestamps and predicted demand in MW.
    """

    # Validate the requested prediction horizon.
    if not isinstance(horizon, int) or horizon != 30:
        raise ValueError(
            "This Granite checkpoint supports a 30-hour prediction horizon."
        )

    # Prepare the latest 512 historical observations.
    context, last_timestamp = prepare_historical_context(history)

    # Generate future hourly timestamps.
    future_timestamps = pd.date_range(
        start=last_timestamp + pd.Timedelta(hours=1),
        periods=horizon,
        freq="h",
    )

    # Retrieve future weather from historical climatology.
    future_weather = prepare_future_weather(
        future_timestamps
    )

    # Combine historical demand with future weather.
    future_values = np.zeros(
        (1, horizon, 7),
        dtype=np.float32,
    )

    future_values[0, :, 1:] = future_weather

    # Convert inputs into PyTorch tensors.
    past_tensor = torch.tensor(
        context[np.newaxis, :, :],
        dtype=torch.float32,
        device=device,
    )

    future_tensor = torch.tensor(
        future_values,
        dtype=torch.float32,
        device=device,
    )

    # Calculate historical context normalization statistics.
    mask = torch.ones_like(past_tensor)

    _, loc, scale = model.scaler(
        past_tensor,
        mask,
    )

    # Normalize future weather using historical statistics.
    normalized_future = model.scaler.transform(
        future_tensor,
        loc,
        scale,
    )

    # Future demand is unknown.
    normalized_future[:, :, 0] = 0.0

    # Generate predictions without calculating gradients.
    with torch.inference_mode():

        output = model(
            past_values=past_tensor,
            future_values=normalized_future,
            return_loss=False,
        )

    # Extract the demand predictions.
    predictions = (
        output.prediction_outputs
        .squeeze(-1)
        .cpu()
        .numpy()[0]
    )

    # Validate prediction output.
    if len(predictions) != horizon or not np.isfinite(predictions).all():
        raise ValueError(
            "Model returned invalid forecast values."
        )

    # Return forecasts with their corresponding UTC timestamps.
    return pd.DataFrame({
        "timestamp_utc": future_timestamps,
        "predicted_demand_mw": predictions,
    })
