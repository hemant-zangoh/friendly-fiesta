"""Normalized REST error contract for the Interview OS API (CAST-22).

Every error response uses one envelope so clients can rely on stable
machine-readable codes and safe human-readable messages. Envelopes never
carry secrets, PII, request payloads, or stack traces, matching the error
rules in docs/api/assessment-sessions.md.
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

VALIDATION_ERROR = "validation_error"
NOT_FOUND = "not_found"
METHOD_NOT_ALLOWED = "method_not_allowed"
INVALID_CURSOR = "invalid_cursor"
INTERNAL_ERROR = "internal_error"
SERVICE_UNAVAILABLE = "service_unavailable"


class ApiError(Exception):
    """Domain-level API error carrying a stable code and HTTP status."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Optional[list] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


def error_envelope(
    code: str,
    message: str,
    details: Optional[list] = None,
    request_id: Optional[str] = None,
) -> dict:
    """Build the single error envelope shape used by every handler."""
    return {
        "code": code,
        "message": message,
        "details": details or [],
        "request_id": request_id,
    }


def _request_id(request: Request) -> Optional[str]:
    return getattr(request.state, "request_id", None)


def _validation_details(exc: RequestValidationError) -> list:
    """Expose only location, type, and message; never the offending input."""
    details = []
    for error in exc.errors():
        details.append(
            {
                "loc": [str(part) for part in error.get("loc", [])],
                "type": str(error.get("type", "unknown")),
                "msg": str(error.get("msg", "Invalid value")),
            }
        )
    return details


def register_error_handlers(app: FastAPI) -> None:
    """Attach normalized envelope handlers for all API error paths."""

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content=error_envelope(
                VALIDATION_ERROR,
                "Request validation failed.",
                _validation_details(exc),
                _request_id(request),
            ),
        )

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError):
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(
                exc.code, exc.message, exc.details, _request_id(request)
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            code = NOT_FOUND
        elif exc.status_code == 405:
            code = METHOD_NOT_ALLOWED
        else:
            code = "http_error"
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(
                code, "The request could not be completed.", None, _request_id(request)
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content=error_envelope(
                INTERNAL_ERROR,
                "Internal server error.",
                None,
                _request_id(request),
            ),
        )
