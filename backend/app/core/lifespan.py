"""FastAPI lifespan: warm every region's model and connect to Postgres at startup."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.app.core import regions as regions_registry
from backend.app.core.settings import get_settings
from backend.app.db.postgres import connect as pg_connect
from backend.app.db.postgres import disconnect as pg_disconnect
from backend.app.db.repositories import (
    email_verification_tokens as verify_tokens_repo,
)
from backend.app.db.repositories import forecasts as forecasts_repo
from backend.app.db.repositories import observations as observations_repo
from backend.app.db.repositories import (
    password_reset_tokens as reset_tokens_repo,
)
from backend.app.db.repositories import sessions as sessions_repo
from backend.app.db.repositories import training_jobs as training_jobs_repo
from backend.app.db.repositories import users as users_repo
from backend.app.ml.loader import load_models_by_name


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the models and connect to Postgres at startup."""
    settings = get_settings()
    unique_models = regions_registry.unique_model_names()
    logger.info(
        "startup: env=%s active_region=%s unique_models=%s jwt=%s",
        settings.APP_ENV,
        settings.ACTIVE_REGION,
        unique_models,
        settings.jwt_enabled,
    )

    # 1. Models. Failures should NOT kill the server. Per-model faults are
    # isolated inside load_models_by_name(): a missing key => /forecast
    # returns 503 for that region; other regions keep working.
    app.state.models = {}
    app.state.device = None
    app.state.model = None

    if settings.SKIP_MODEL_LOAD:
        logger.warning(
            "SKIP_MODEL_LOAD=true - skipping model warmup. /forecast "
            "will return 503 for every region; auth and admin routes "
            "are unaffected. Set SKIP_MODEL_LOAD=false to enable ML."
        )
    else:
        try:
            models, device = load_models_by_name(unique_models)
            app.state.models = models
            app.state.device = device
            # Back-compat: expose the ACTIVE_MODEL_NAME as app.state.model so
            # any legacy code or test harness that reads it still works.
            app.state.model = models.get(settings.ACTIVE_MODEL_NAME)
            logger.info(
                "models ready on device=%s: %s",
                device,
                sorted(models.keys()),
            )
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "model warmup failed entirely: %s - /forecast will return 503",
                exc,
            )

    # 2. PostgreSQL / Supabase (optional).
    connected = await pg_connect()
    app.state.db_connected = connected
    if connected:
        from backend.app.db.postgres import get_db
        db = get_db()
        # Repos keep ensure_indexes() no-ops now (indexes live in the
        # SQL migration), but we call them so adding one later lands
        # in a single familiar place.
        await forecasts_repo.ensure_indexes(db)
        await observations_repo.ensure_indexes(db)
        await users_repo.ensure_indexes(db)
        await sessions_repo.ensure_indexes(db)
        await reset_tokens_repo.ensure_indexes(db)
        await verify_tokens_repo.ensure_indexes(db)
        await training_jobs_repo.ensure_indexes(db)
        logger.info("postgres repositories ready")

    try:
        yield
    finally:
        logger.info("shutdown")
        app.state.model = None
        app.state.models = {}
        app.state.device = None
        await pg_disconnect()
        app.state.db_connected = False
