"""Public HTTP API, version 1."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.api.v1 import (
    admin,
    auth,
    forecast,
    health,
    history,
    regions,
)


api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(admin.router)
api_v1_router.include_router(forecast.router)
api_v1_router.include_router(history.router)
api_v1_router.include_router(regions.router)