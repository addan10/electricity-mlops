"""Custom exceptions and FastAPI exception handlers.

All endpoints return one error envelope shape: {"code", "message", "details?"}.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.schemas.common import ErrorEnvelope


logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base class for domain errors raised by services."""

    code: str = "app_error"
    http_status: int = 500

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class InsufficientHistoryError(AppError):
    code = "insufficient_history"
    http_status = 422


class DatasetNotFoundError(AppError):
    code = "dataset_not_found"
    http_status = 503


class ModelLoadError(AppError):
    code = "model_load_failed"
    http_status = 503


class ValidationError(AppError):
    code = "validation_error"
    http_status = 422


def _envelope(code: str, message: str, details: dict[str, Any] | None = None) -> dict:
    return ErrorEnvelope(code=code, message=message, details=details).model_dump()


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    logger.warning("app_error: %s - %s", exc.code, exc.message)
    return JSONResponse(
        status_code=exc.http_status,
        content=_envelope(exc.code, exc.message, exc.details),
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=_envelope(
            code="http_error",
            message=str(exc.detail) if exc.detail is not None else "",
        ),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content=_envelope(
            code="validation_error",
            message="Request validation failed.",
            details={"errors": exc.errors()},
        ),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled exception")
    return JSONResponse(
        status_code=500,
        content=_envelope(code="internal_error", message="Unexpected server error."),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the handlers to the FastAPI app."""
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)