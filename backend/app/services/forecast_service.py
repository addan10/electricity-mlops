"""Forecast service: readiness check + model inference + history save."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import pandas as pd

from backend.app.core import regions as regions_registry
from backend.app.core.errors import InsufficientHistoryError, ModelLoadError
from backend.app.core.settings import get_settings
from backend.app.db.postgres import get_db, is_connected
from backend.app.db.repositories import forecasts as forecasts_repo
from backend.app.ml.history_provider import (
    load_unified_history,
    load_unified_history_async,
)
from backend.app.ml.predictor import predict_demand
from backend.app.ml.registry import get_active_model_version
from backend.app.schemas.forecast import (
    ForecastListResponse,
    ForecastPoint,
    ForecastQuantiles,
    ForecastResponse,
    ForecastSummary,
)
from backend.app.services.region_service import (
    RegionNotFoundError,
    RegionNotReadyError,
)


logger = logging.getLogger(__name__)

REQUIRED_CONTEXT_LENGTH = 512


def _count_continuous_hours(
    history: pd.DataFrame, limit: int
) -> tuple[int, pd.Timestamp | None]:
    if history.empty:
        return 0, None
    history = history.sort_values("UTC Time at End of Hour").reset_index(drop=True)
    latest = history["UTC Time at End of Hour"].iloc[-1]
    available = 1
    for i in range(len(history) - 2, -1, -1):
        current = history["UTC Time at End of Hour"].iloc[i + 1]
        previous = history["UTC Time at End of Hour"].iloc[i]
        if (current - previous) != pd.Timedelta(hours=1):
            break
        available += 1
        if available >= limit:
            break
    return available, latest


def check_forecast_readiness(history: pd.DataFrame | None = None) -> dict:
    """Return a readiness report. If history is None, loads the sync (CSV) version."""
    if history is None:
        history = load_unified_history()
    available, latest = _count_continuous_hours(history, REQUIRED_CONTEXT_LENGTH)
    missing = max(0, REQUIRED_CONTEXT_LENGTH - available)
    return {
        "forecast_ready": available >= REQUIRED_CONTEXT_LENGTH,
        "required_observations": REQUIRED_CONTEXT_LENGTH,
        "available_observations": available,
        "missing_observations": missing,
        "latest_timestamp_utc": latest if latest is not None else None,
    }


async def check_forecast_readiness_async() -> dict:
    history = await load_unified_history_async()
    return check_forecast_readiness(history)


def _validate_region_for_forecast(
    region_id: str,
) -> regions_registry.RegionConfig:
    """Raise if the region is unknown or has no model available."""
    cfg = regions_registry.get_region(region_id)
    if cfg is None:
        raise RegionNotFoundError(f"Unknown region: {region_id}")
    if cfg.model_name is None or not regions_registry.has_model(cfg):
        raise RegionNotReadyError(
            f"No forecast model for region '{region_id}' yet.",
            details={"region": region_id},
        )
    return cfg


async def generate_forecast(
    model: Any,
    device: Any,
    horizon: int = 30,
    *,
    user_id: str | None = None,
    region: str | None = None,
    models: dict[str, Any] | None = None,
) -> ForecastResponse:
    """Load region history, run the matching model, save to Mongo, return response.

    region:  optional override. Falls back to ACTIVE_REGION.
    model:   legacy single-model handle. Used when `models` is None.
    models:  dict {model_name: loaded model}. When provided, the service
             picks the model whose name matches the region's config, so
             several regions can be forecast from one process.

    Response includes `model_name` and `model_mode` so the UI can tell
    operators whether this region ran on its own fine-tune or on the
    base Granite checkpoint in zero-shot mode.
    """
    settings = get_settings()
    chosen_region = (region or settings.ACTIVE_REGION).lower()
    cfg = _validate_region_for_forecast(chosen_region)

    # Pick the right model. When a `models` dict is supplied (normal
    # request path), use the region's declared model_name. Otherwise fall
    # back to the legacy single `model` argument (tests, warm-up probes).
    chosen_model = None
    if models is not None:
        chosen_model = models.get(cfg.model_name) if cfg.model_name else None
    if chosen_model is None:
        chosen_model = model

    if chosen_model is None:
        raise ModelLoadError(
            f"The forecast model for region '{chosen_region}' is not loaded "
            "on this server. Check /api/v1/health/ready for details."
        )

    history = await load_unified_history_async(chosen_region)
    readiness = check_forecast_readiness(history)

    if not readiness["forecast_ready"]:
        raise InsufficientHistoryError(
            (
                "Insufficient continuous history: have "
                f"{readiness['available_observations']}/"
                f"{readiness['required_observations']} hourly observations."
            ),
            details={
                "region": chosen_region,
                "required_observations": readiness["required_observations"],
                "available_observations": readiness["available_observations"],
                "missing_observations": readiness["missing_observations"],
                "latest_timestamp_utc": (
                    readiness["latest_timestamp_utc"].isoformat()
                    if readiness["latest_timestamp_utc"] is not None
                    else None
                ),
            },
        )

    forecast_df = await asyncio.to_thread(
        predict_demand, chosen_model, device, history, horizon
    )

    points: list[ForecastPoint] = []
    for _, row in forecast_df.iterrows():
        quantiles = None
        if "q10" in forecast_df.columns:
            quantiles = ForecastQuantiles(
                q10=float(row["q10"]),
                q20=float(row["q20"]),
                q30=float(row["q30"]),
                q40=float(row["q40"]),
                q50=float(row["q50"]),
                q60=float(row["q60"]),
                q70=float(row["q70"]),
                q80=float(row["q80"]),
                q90=float(row["q90"]),
            )
        points.append(
            ForecastPoint(
                timestamp_utc=row["timestamp_utc"],
                predicted_demand_mw=round(float(row["predicted_demand_mw"]), 2),
                quantiles=quantiles,
            )
        )

    response = ForecastResponse(
        region=chosen_region,
        horizon_hours=horizon,
        forecast_count=len(points),
        model_version=get_active_model_version(),
        model_name=cfg.model_name,
        model_mode=cfg.model_mode,
        weather_source="historical_climatology",
        forecast=points,
    )

    if is_connected():
        try:
            db = get_db()
            forecast_id = await forecasts_repo.save(
                db,
                user_id=user_id,
                region=response.region,
                horizon_hours=response.horizon_hours,
                model_version=response.model_version,
                forecast_payload=response.model_dump(),
            )
            response.forecast_id = forecast_id
        except Exception:
            # Loud on purpose: a silent warning here hid a TypeError for a
            # whole release, so every forecast ran but none persisted and
            # the Reports page stayed empty with no clue why.
            logger.exception(
                "failed to persist forecast run (region=%s, user=%s)",
                response.region,
                user_id,
            )

    return response


async def get_forecast_by_id(
    forecast_id: str, *, user_id: str | None = None
) -> ForecastResponse | None:
    """Rehydrate a previously saved forecast run.

    `user_id` scopes the query to the caller unless it's None (admin).
    Returns None when the id is unknown, malformed, or belongs to a
    different user - the route turns that into a 404.
    """
    if not is_connected():
        return None
    db = get_db()
    doc = await forecasts_repo.find_by_id(db, forecast_id, user_id=user_id)
    if doc is None:
        return None
    payload = doc.get("payload") or {}
    # The payload was saved with model_dump(), so field types survive a
    # straight validate_python round-trip. The stored forecast_id is the
    # canonical one from this row.
    payload["forecast_id"] = str(doc["_id"])
    return ForecastResponse.model_validate(payload)


async def list_forecasts(
    region: str | None = None,
    user_id: str | None = None,
    limit: int = 20,
) -> ForecastListResponse:
    """List past forecast runs. Empty list when Mongo is off."""
    if not is_connected():
        return ForecastListResponse(count=0, items=[])

    db = get_db()
    rows = await forecasts_repo.list_recent(
        db, region=region, user_id=user_id, limit=limit
    )
    items = [ForecastSummary(**row) for row in rows]
    return ForecastListResponse(count=len(items), items=items)
