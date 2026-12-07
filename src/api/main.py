
"""
Main FastAPI application.

Registers API routes and application metadata.
"""

from fastapi import FastAPI

from src.api.routes import health, forecast

from src.api.routes import health, forecast, history


# Create FastAPI application.
app = FastAPI(
    title="Electricity Demand Forecasting API",
    description=(
        "API for hourly electricity demand forecasting "
        "using a fine-tuned Granite time-series model."
    ),
    version="1.0.0",
)


# Register API routers.
app.include_router(
    health.router,
    prefix="/api/v1",
)

app.include_router(
    forecast.router,
    prefix="/api/v1",
)

app.include_router(
    history.router,
    prefix="/api/v1",
)


@app.get("/")
def root():
    """
    Return basic API information.
    """

    return {
        "success": True,
        "message": "Electricity Demand Forecasting API",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
