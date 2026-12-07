"""Request and response models for the history endpoint."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HourlyObservation(BaseModel):
    """One hourly demand + weather observation uploaded by a client."""

    model_config = ConfigDict(extra="forbid")

    timestamp_utc: datetime
    demand_mw: float = Field(gt=0)
    t2m: float
    t2mdew: float
    t2mwet: float
    qv2m: float
    rh2m: float = Field(ge=0, le=100)
    prectotcorr: float = Field(ge=0)

    @field_validator("timestamp_utc")
    @classmethod
    def _require_timezone(cls, v: datetime) -> datetime:
        if v.tzinfo is None or v.utcoffset() is None:
            raise ValueError("timestamp_utc must include a timezone or UTC offset.")
        return v


class HistoryIngestionRequest(BaseModel):
    """Batch of observations to ingest."""

    model_config = ConfigDict(extra="forbid")

    records: list[HourlyObservation] = Field(min_length=1, max_length=1000)


class HistoryIngestionResponse(BaseModel):
    """Response for POST /history."""

    model_config = ConfigDict(extra="forbid")

    success: bool = True
    inserted_count: int
    updated_count: int
    total_records: int
    latest_timestamp_utc: datetime | None


class HistoryReadinessResponse(BaseModel):
    """Response for GET /history/readiness."""

    model_config = ConfigDict(extra="forbid")

    success: bool = True
    forecast_ready: bool
    required_observations: int
    available_observations: int
    missing_observations: int
    latest_timestamp_utc: datetime | None