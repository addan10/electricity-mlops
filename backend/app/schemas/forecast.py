"""Request and response models for the forecast endpoint."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ForecastQuantiles(BaseModel):
    """Prediction quantiles for a single hour."""

    model_config = ConfigDict(extra="forbid")

    q10: float
    q20: float
    q30: float
    q40: float
    q50: float
    q60: float
    q70: float
    q80: float
    q90: float


class ForecastPoint(BaseModel):
    """One hourly forecast point."""

    model_config = ConfigDict(extra="forbid")

    timestamp_utc: datetime
    predicted_demand_mw: float
    quantiles: ForecastQuantiles | None = None


class ForecastResponse(BaseModel):
    """Response for GET /forecast."""

    model_config = ConfigDict(extra="forbid")

    success: bool = True
    forecast_id: str | None = Field(
        default=None,
        description="Mongo id of the saved forecast run (null when Mongo is off).",
    )
    region: str
    horizon_hours: int
    forecast_count: int
    model_version: str
    model_name: str | None = Field(
        default=None,
        description="Folder name of the model used (e.g. granite-electricity-finetuned).",
    )
    model_mode: str | None = Field(
        default=None,
        description='"fine_tuned" when the model was trained on this region; '
                    '"zero_shot" when a base Granite checkpoint was used as-is.',
    )
    weather_source: str = Field(
        description='Where future weather came from. Today: "historical_climatology".',
    )
    forecast: list[ForecastPoint]


class ForecastSummary(BaseModel):
    """One row in the forecast history list."""

    model_config = ConfigDict(extra="forbid")

    id: str
    region: str
    horizon_hours: int
    model_version: str
    created_at: datetime
    first_timestamp_utc: datetime | None = None
    # Who ran it. Populated for admins so the Reports page can group by
    # customer; left None for a normal user, whose list is already
    # scoped to their own runs.
    user_id: str | None = None
    user_email: str | None = None


class ForecastListResponse(BaseModel):
    """Response for GET /forecasts."""

    model_config = ConfigDict(extra="forbid")

    success: bool = True
    count: int
    items: list[ForecastSummary]