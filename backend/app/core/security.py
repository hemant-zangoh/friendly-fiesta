"""Interview OS API security headers (CAST-50).

The API owns a strict response-header policy because this application
currently serves JSON only and has no static frontend assets. A future
browser application served from another layer will need its own approved
Content-Security-Policy rather than weakening this API policy.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

from fastapi import FastAPI, Request


API_SECURITY_HEADERS: Mapping[str, str] = MappingProxyType(
    {
        "Content-Security-Policy": (
            "default-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'none'; "
            "form-action 'none'"
        ),
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": (
            "camera=(), microphone=(), geolocation=(), "
            "payment=(), usb=()"
        ),
    }
)


def register_security_headers(app: FastAPI) -> None:
    """Attach the API security-header policy to an application."""

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for header_name, header_value in API_SECURITY_HEADERS.items():
            response.headers[header_name] = header_value
        return response
