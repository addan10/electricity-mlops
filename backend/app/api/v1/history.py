"""History endpoints: /history (admin POST) and /history/readiness (public)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.app.api.deps import require_role
from backend.app.schemas.history import (
    HistoryIngestionRequest,
    HistoryIngestionResponse,
    HistoryReadinessResponse,
)
from backend.app.services.history_service import (
    get_history_readiness,
    upsert_history,
)


router = APIRouter(prefix="/history", tags=["History"])


@router.post(
    "",
    response_model=HistoryIngestionResponse,
    dependencies=[Depends(require_role("admin"))],
)
async def ingest_history(
    request: HistoryIngestionRequest,
) -> HistoryIngestionResponse:
    """Insert new hourly observations or update existing timestamps.

    Admin-only: ingesting raw data feeds the model, so writes are gated.
    Writes to Mongo when connected, otherwise appends to the live CSV.
    """
    records = [r.model_dump() for r in request.records]
    result = await upsert_history(records)
    return HistoryIngestionResponse(**result)


@router.get("/readiness", response_model=HistoryReadinessResponse)
async def readiness() -> HistoryReadinessResponse:
    """Return the current historical data readiness status.

    Public: the frontend uses this to show a readiness tile before login.
    """
    data = await get_history_readiness()
    return HistoryReadinessResponse(**data)