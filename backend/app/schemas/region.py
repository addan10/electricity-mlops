"""Region metadata + historical observation schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Region(BaseModel):
    """One region's metadata + availability flags."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    timezone: str
    has_data: bool
    has_model: bool
    model_version: str | None = None
    model_mode: str | None = None  # "fine_tuned" | "zero_shot" | None


class RegionListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    success: bool = True
    count: int
    items: list[Region]


class HistoryPoint(BaseModel):
    """One hourly historical observation. Weather fields are optional
    because 'day' resolution may drop rows that don't have a full set."""

    model_config = ConfigDict(extra="forbid")

    timestamp_utc: datetime
    demand_mw: float
    t2m: float | None = None
    t2mdew: float | None = None
    t2mwet: float | None = None
    qv2m: float | None = None
    rh2m: float | None = None
    prectotcorr: float | None = None


class HistoryResponse(BaseModel):
    """Response for GET /regions/{id}/history."""

    model_config = ConfigDict(extra="forbid")

    success: bool = True
    region: str
    resolution: str
    count: int
    start_utc: datetime | None
    end_utc: datetime | None
    items: list[HistoryPoint]