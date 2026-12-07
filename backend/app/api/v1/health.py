"""Health endpoints: /health/live and /health/ready."""

from __future__ import annotations

from fastapi import APIRouter, Request

from backend.app.core.settings import get_settings
from backend.app.db.postgres import is_connected as db_is_connected


router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
def live():
    """Liveness probe: is the process running?"""
    return {"status": "live"}


@router.get("/ready")
def ready(request: Request):
    """Readiness probe: model loaded + dataset reachable + database (if configured)."""
    settings = get_settings()
    model_ok = getattr(request.app.state, "model", None) is not None
    data_ok = settings.active_region_history_csv.exists()
    db_configured = bool(settings.DATABASE_URL)
    db_ok = db_is_connected() if db_configured else True

    is_ready = model_ok and data_ok and db_ok
    return {
        "status": "ready" if is_ready else "not_ready",
        "model_loaded": model_ok,
        "data_reachable": data_ok,
        # Kept under the legacy key names so the frontend health widget
        # keeps rendering without a redeploy; they now report Postgres.
        "mongo_configured": db_configured,
        "mongo_connected": db_is_connected(),
        "active_region": settings.ACTIVE_REGION,
        "active_model": settings.ACTIVE_MODEL_NAME,
    }
