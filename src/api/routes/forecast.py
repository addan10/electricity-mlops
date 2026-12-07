
"""
Forecast API routes.

Provides HTTP endpoints for electricity demand forecasting.
"""

from fastapi import APIRouter, HTTPException, Query

from src.api.services.forecast_service import generate_forecast


router = APIRouter(
    prefix="/forecast",
    tags=["Forecast"],
)


@router.get("")
def get_forecast(
    horizon: int = Query(
        default=30,
        ge=30,
        le=30,
        description="Forecast horizon in hours.",
    ),
):
    """
    Return hourly electricity demand predictions.
    """

    try:
        return generate_forecast(horizon=horizon)

    except ValueError as error:
        # Invalid or insufficient input data.
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    except FileNotFoundError as error:
        # Required dataset is unavailable.
        raise HTTPException(
            status_code=503,
            detail=str(error),
        ) from error

    except Exception as error:
        # Unexpected inference or service failure.
        raise HTTPException(
            status_code=500,
            detail="Forecast generation failed.",
        ) from error
