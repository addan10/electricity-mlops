
"""
Health check API routes.
"""

from fastapi import APIRouter


# Create health router.
router = APIRouter(
    prefix="/health",
    tags=["Health"],
)


@router.get("")
def health_check():
    """
    Return application health status.
    """

    return {
        "success": True,
        "service": "electricity-demand-forecasting",
        "status": "healthy",
    }
