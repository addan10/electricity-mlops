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
    """Readiness probe: model loaded + data source reachable + database.

    Data source counts as reachable when EITHER the on-disk CSV exists OR
    the Postgres pool is connected (and the migration has observation rows
    somewhere in it). On Render we ship without CSVs; Supabase is the one
    source of truth, so CSV-missing is not a failure if the DB is up.
    """
    settings = get_settings()
    model_ok = getattr(request.app.state, "model", None) is not None
    csv_ok = settings.active_region_history_csv.exists()
    db_configured = bool(settings.DATABASE_URL)
    db_ok = db_is_connected() if db_configured else True
    data_ok = csv_ok or (db_configured and db_ok)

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
