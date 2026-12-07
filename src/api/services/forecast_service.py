
"""
Forecast service.

Coordinates historical data loading, history readiness checks,
and Granite demand prediction.
"""

from functools import lru_cache

import pandas as pd

from src.inference.model_loader import load_model
from src.inference.history_provider import load_unified_history
from src.inference.predictor import predict_demand


# Granite requires 512 continuous hourly observations.
REQUIRED_CONTEXT_LENGTH = 512


@lru_cache(maxsize=1)
def get_model():
    """
    Load and cache the Granite model.

    The model is loaded only once per application process.
    """

    return load_model()


def check_forecast_readiness(history):
    """
    Check whether sufficient continuous hourly observations exist.

    Args:
        history: Combined historical and live observations.

    Returns:
        dict: Forecast readiness information.
    """

    # Handle empty history.
    if history.empty:
        available = 0
        latest_timestamp = None

    else:
        # Sort observations chronologically.
        history = history.sort_values(
            "UTC Time at End of Hour"
        ).reset_index(drop=True)

        # Identify the latest available timestamp.
        latest_timestamp = history[
            "UTC Time at End of Hour"
        ].iloc[-1]

        # Count continuous hourly observations backwards.
        available = 1

        for index in range(len(history) - 2, -1, -1):

            current_timestamp = history[
                "UTC Time at End of Hour"
            ].iloc[index + 1]

            previous_timestamp = history[
                "UTC Time at End of Hour"
            ].iloc[index]

            # Stop when an hourly gap is found.
            if (
                current_timestamp - previous_timestamp
            ) != pd.Timedelta(hours=1):
                break

            available += 1

            if available >= REQUIRED_CONTEXT_LENGTH:
                break

    # Calculate how many observations are missing.
    missing = max(
        0,
        REQUIRED_CONTEXT_LENGTH - available,
    )

    return {
        "forecast_ready": available >= REQUIRED_CONTEXT_LENGTH,
        "required_observations": REQUIRED_CONTEXT_LENGTH,
        "available_observations": available,
        "missing_observations": missing,
        "latest_timestamp_utc": (
            latest_timestamp.isoformat()
            if latest_timestamp is not None
            else None
        ),
    }


def generate_forecast(horizon=30):
    """
    Generate electricity demand forecasts.

    Args:
        horizon: Number of future hourly predictions.

    Returns:
        dict: Forecast timestamps and predicted demand values.

    Raises:
        ValueError: If sufficient continuous history is unavailable.
    """

    # Load historical and live observations.
    history = load_unified_history()

    # Check history readiness before loading the model.
    readiness = check_forecast_readiness(history)

    if not readiness["forecast_ready"]:
        raise ValueError(
            "Insufficient continuous historical observations. "
            f"Required: {readiness['required_observations']}, "
            f"Available: {readiness['available_observations']}, "
            f"Missing: {readiness['missing_observations']}, "
            f"Latest timestamp: {readiness['latest_timestamp_utc']}. "
            "Forecast cannot be generated."
        )

    # Load the model only after history passes readiness checks.
    model, device = get_model()

    # Generate demand predictions.
    forecast = predict_demand(
        model=model,
        device=device,
        history=history,
        horizon=horizon,
    )

    # Convert timestamps and predictions into API-friendly data.
    records = []

    for _, row in forecast.iterrows():
        records.append({
            "timestamp_utc": row["timestamp_utc"].isoformat(),
            "predicted_demand_mw": round(
                float(row["predicted_demand_mw"]),
                2,
            ),
        })

    # Return structured forecast information.
    return {
        "success": True,
        "horizon_hours": horizon,
        "forecast_count": len(records),
        "forecast": records,
    }
