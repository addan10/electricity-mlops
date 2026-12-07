"""Regions endpoints: /regions, /regions/{id}, /regions/{id}/history."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Path, Query

from backend.app.schemas.region import (
    HistoryResponse,
    Region,
    RegionListResponse,
)
from backend.app.services.region_service import (
    get_region_history,
    get_region_metadata,
    list_regions,
)


router = APIRouter(prefix="/regions", tags=["Regions"])


@router.get("", response_model=RegionListResponse)
def regions() -> RegionListResponse:
    """List every region the backend knows about with availability flags."""
    return list_regions()


@router.get("/{region_id}", response_model=Region)
def one_region(
    region_id: str = Path(description="Region id, e.g. 'columbus'."),
) -> Region:
    """Return metadata + availability for one region."""
    return get_region_metadata(region_id)


@router.get("/{region_id}/history", response_model=HistoryResponse)
async def region_history(
    region_id: str = Path(description="Region id."),
    start: datetime | None = Query(
        default=None, description="ISO start timestamp (UTC)."
    ),
    end: datetime | None = Query(
        default=None, description="ISO end timestamp (UTC)."
    ),
    resolution: str = Query(
        default="hour", pattern="^(hour|day)$", description="'hour' or 'day'."
    ),
    limit: int = Query(default=1000, ge=1, le=10000),
) -> HistoryResponse:
    """Return historical observations for a region. Public."""
    return await get_region_history(
        region_id,
        start=start,
        end=end,
        resolution=resolution,
        limit=limit,
    )