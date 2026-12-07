"""Forecast endpoints: /forecast (one-shot) and /forecasts (history)."""

from __future__ import annotations

import io

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import StreamingResponse

from backend.app.api.deps import get_current_user
from backend.app.schemas.auth import UserPublic
from backend.app.schemas.forecast import ForecastListResponse, ForecastResponse
from backend.app.services.forecast_service import (
    generate_forecast,
    get_forecast_by_id,
    list_forecasts,
)


router = APIRouter(tags=["Forecast"])


@router.get("/forecast", response_model=ForecastResponse)
async def get_forecast(
    request: Request,
    current_user: UserPublic = Depends(get_current_user),
    region: str | None = Query(
        default=None,
        description="Region id (defaults to ACTIVE_REGION). Unknown region -> 404; "
                    "known region without a model -> 503 'region_not_ready'.",
    ),
    horizon: int = Query(
        default=30,
        ge=30,
        le=30,
        description="Forecast horizon in hours (fixed at 30 for this checkpoint).",
    ),
) -> ForecastResponse:
    """Return hourly electricity demand predictions for the chosen region."""
    model = request.app.state.model
    device = request.app.state.device
    models = getattr(request.app.state, "models", {}) or {}
    return await generate_forecast(
        model=model,
        device=device,
        horizon=horizon,
        user_id=current_user.id,
        region=region,
        models=models,
    )


@router.get("/forecasts", response_model=ForecastListResponse)
async def get_forecast_history(
    current_user: UserPublic = Depends(get_current_user),
    region: str | None = Query(
        default=None, description="Filter by region id (defaults to all)."
    ),
    limit: int = Query(default=20, ge=1, le=200),
) -> ForecastListResponse:
    """List past forecasts. Users see their own; admins see all."""
    filter_user_id = None if current_user.role == "admin" else current_user.id
    return await list_forecasts(
        region=region, user_id=filter_user_id, limit=limit
    )


@router.get("/forecasts/{forecast_id}", response_model=ForecastResponse)
async def get_forecast_by_id_route(
    forecast_id: str = Path(..., description="Mongo _id as hex."),
    current_user: UserPublic = Depends(get_current_user),
) -> ForecastResponse:
    """Return the full stored forecast (points + metadata). Non-admins
    can only read their own; other ids return 404 so the endpoint is
    not an id-guessing oracle."""
    scope = None if current_user.role == "admin" else current_user.id
    result = await get_forecast_by_id(forecast_id, user_id=scope)
    if result is None:
        raise HTTPException(status_code=404, detail="Forecast not found.")
    return result


@router.get("/forecasts/{forecast_id}/export")
async def export_forecast(
    forecast_id: str = Path(..., description="Mongo _id as hex."),
    fmt: str = Query(
        default="xlsx",
        pattern="^(xlsx|csv)$",
        description="Output format: xlsx (Excel) or csv.",
    ),
    current_user: UserPublic = Depends(get_current_user),
) -> StreamingResponse:
    """Download one saved forecast as Excel (.xlsx) or CSV.

    The sheet carries one header row plus one row per predicted hour,
    including the nine quantile bands when the model produced them.
    Metadata about the run (region, model version, created_at) sits in
    a second sheet so analysts can see provenance without hunting.
    """
    scope = None if current_user.role == "admin" else current_user.id
    forecast = await get_forecast_by_id(forecast_id, user_id=scope)
    if forecast is None:
        raise HTTPException(status_code=404, detail="Forecast not found.")

    filename_stamp = forecast_id[:12]
    region = forecast.region

    if fmt == "csv":
        from backend.app.services.forecast_export import to_csv_bytes
        data = to_csv_bytes(forecast)
        return StreamingResponse(
            io.BytesIO(data),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="forecast_{region}_{filename_stamp}.csv"'
                )
            },
        )

    from backend.app.services.forecast_export import to_xlsx_bytes
    data = to_xlsx_bytes(forecast)
    return StreamingResponse(
        io.BytesIO(data),
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": (
                f'attachment; filename="forecast_{region}_{filename_stamp}.xlsx"'
            )
        },
    )