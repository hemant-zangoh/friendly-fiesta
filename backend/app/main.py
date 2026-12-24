"""Interview OS versioned REST API foundation (CAST-22).

Composes the /api/v1 router with liveness/readiness health endpoints,
request correlation, the normalized error envelope, and a bounded
pagination reference route. Authentication is an explicit seam here and
lands with CAST-24 before any protected route is released.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
import uuid
from typing import AsyncIterator, Optional

from fastapi import APIRouter, FastAPI, Query, Request

from backend.app.core.database import (
    configured_database_path,
    development_connection,
    migrate_up,
)
from backend.app.core.errors import (
    SERVICE_UNAVAILABLE,
    ApiError,
    register_error_handlers,
)
from backend.app.core.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, paginate
from backend.app.core.security import register_security_headers
from backend.app.domains.assessment.router import router as assessment_router
from backend.app.domains.auth.router import router as auth_router
from backend.app.domains.authoring.router import router as authoring_router
from backend.app.domains.invitations.router import router as invitations_router
from backend.app.domains.readiness.router import router as readiness_router

API_V1_PREFIX = "/api/v1"
SAMPLE_IDS = tuple(f"sample-{number:04d}" for number in range(1, 151))


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Apply the configured migration chain once during application startup."""
    connection = None
    try:
        connection = development_connection(configured_database_path())
        migrate_up(connection)
    finally:
        if connection is not None:
            connection.close()
    yield


app = FastAPI(title="Interview OS API", version="1.0.0", lifespan=lifespan)
register_error_handlers(app)
register_security_headers(app)


@app.middleware("http")
async def request_correlation(request: Request, call_next):
    """Attach or generate a request id and echo it on the response."""
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


api_v1 = APIRouter()


@api_v1.get("/health/live")
def health_live() -> dict:
    """Liveness probe: the API process is serving requests."""
    return {"status": "ok"}


@api_v1.get("/health/ready")
def health_ready() -> dict:
    """Readiness probe: the storage adapter and migration chain apply."""
    connection = None
    try:
        connection = development_connection(configured_database_path())
        migrate_up(connection)
    except Exception:
        raise ApiError(503, SERVICE_UNAVAILABLE, "Storage is not ready.")
    finally:
        if connection is not None:
            connection.close()
    return {"status": "ready"}


@api_v1.get("/samples")
def list_samples(
    limit: int = Query(DEFAULT_PAGE_SIZE, ge=1),
    cursor: Optional[str] = Query(None),
) -> dict:
    """Bounded pagination reference route over fixed sample identifiers."""
    return paginate(SAMPLE_IDS, limit=limit, cursor=cursor)


app.include_router(api_v1, prefix=API_V1_PREFIX)
app.include_router(auth_router, prefix=API_V1_PREFIX)
app.include_router(authoring_router, prefix=API_V1_PREFIX)
app.include_router(invitations_router, prefix=API_V1_PREFIX)
app.include_router(readiness_router, prefix=API_V1_PREFIX)
app.include_router(assessment_router, prefix=API_V1_PREFIX)
