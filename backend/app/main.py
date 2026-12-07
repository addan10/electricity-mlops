"""FastAPI application entry point.

Run locally:
    uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1 import api_v1_router
from backend.app.core.errors import register_exception_handlers
from backend.app.core.lifespan import lifespan
from backend.app.core.logging import configure_logging
from backend.app.core.settings import get_settings


settings = get_settings()
configure_logging(settings.LOG_LEVEL)


app = FastAPI(
    title="Electricity Demand Forecasting API",
    description=(
        "Hourly electricity demand forecasting for US EIA cities using a "
        "fine-tuned IBM Granite TinyTimeMixer (TTM R3) model. "
        "Active region: Columbus (fine-tuned). Future weather is sourced "
        "from historical climatology; the `weather_source` field in every "
        "forecast response names it explicitly."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)
app.include_router(api_v1_router)


@app.get("/")
def root() -> dict:
    """Minimal landing payload."""
    return {
        "success": True,
        "message": "Electricity Demand Forecasting API",
        "docs": "/docs",
        "live": "/api/v1/health/live",
        "ready": "/api/v1/health/ready",
    }