
"""
Live history ingestion API.

Accepts hourly demand and weather observations
and stores them through the history service.
"""

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from src.api.services.history_service import (
    upsert_history,
    get_history_readiness,
)


# Create history router.
router = APIRouter(
    prefix="/history",
    tags=["History"],
)


class HourlyObservation(BaseModel):
    """Validate one hourly demand and weather observation."""

    model_config = ConfigDict(extra="forbid")

    timestamp_utc: datetime

    demand_mw: float = Field(gt=0)
    t2m: float
    t2mdew: float
    t2mwet: float
    qv2m: float
    rh2m: float = Field(ge=0, le=100)
    prectotcorr: float = Field(ge=0)

    def validate_timestamp_timezone(self):
        """Require a timezone-aware timestamp."""

        if (
            self.timestamp_utc.tzinfo is None
            or self.timestamp_utc.utcoffset() is None
        ):
            raise ValueError(
                "timestamp_utc must include a timezone or UTC offset."
            )


class HistoryIngestionRequest(BaseModel):
    """Validate a batch of hourly observations."""

    model_config = ConfigDict(extra="forbid")

    records: list[HourlyObservation] = Field(
        min_length=1,
        max_length=1000,
    )


@router.post("")
def ingest_history(request: HistoryIngestionRequest):
    """
    Insert new observations or update existing timestamps.
    """

    try:
        # Validate timezone information for every observation.
        for record in request.records:
            record.validate_timestamp_timezone()

        # Convert validated models into dictionaries.
        records = [
            record.model_dump()
            for record in request.records
        ]

        # Save observations through the storage service.
        result = upsert_history(records)

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Failed to store historical observations.",
        ) from error


@router.get("/readiness")
def history_readiness():
    """
    Return the current historical data readiness status.
    """

    try:
        # Call the readiness function from history_service.py.
        return get_history_readiness()

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Unable to check history readiness.",
        ) from error
