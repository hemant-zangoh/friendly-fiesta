"""Assessment release lifecycle endpoints (CAST-40).

Publishing, scheduling, ending, and reading released assessments. Routes
reuse the authoring tenant guard and CSRF rules; the guard is defined here
to avoid an import cycle with the authoring CRUD router that mounts this
module. Released content is immutable; corrections publish new versions.
"""

from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request

from backend.app.core.auth import AuthContext
from backend.app.core.deps import (
    current_principal,
    get_connection,
    require_same_origin,
)
from backend.app.core.errors import ApiError
from backend.app.core.pagination import DEFAULT_PAGE_SIZE
from backend.app.domains.authoring.release import service as releases
from backend.app.domains.authoring.schemas import (
    PublishIn,
    ReleaseDetailOut,
    ReleaseOut,
    ReleasePageOut,
    ReleaseStatus,
)

router = APIRouter(tags=["assessment-release"])


def require_workspace_recruiter(
    request: Request,
    context: AuthContext = Depends(current_principal),
):
    """Enforce recruiter membership for the path-scoped workspace."""
    organization_id = request.path_params["organization_id"]
    for membership in context.principal.memberships:
        if (
            membership.organization_id == organization_id
            and membership.role_name == "recruiter"
        ):
            return membership
    raise ApiError(
        403,
        "membership_required",
        "Workspace membership or role is required.",
    )


@router.post(
    "/{organization_id}/drafts/{draft_id}/publish",
    response_model=ReleaseDetailOut,
    summary="Validate, snapshot, and publish a draft as an immutable release",
)
def publish_draft(
    organization_id: str,
    draft_id: str,
    body: PublishIn,
    context: AuthContext = Depends(current_principal),
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> ReleaseDetailOut:
    return releases.publish(
        connection,
        organization_id,
        draft_id,
        body,
        context.principal.id,
    )


@router.post(
    "/{organization_id}/assessments/{assessment_id}/end",
    response_model=ReleaseOut,
    summary="End a release irreversibly",
)
def end_assessment(
    organization_id: str,
    assessment_id: str,
    context: AuthContext = Depends(current_principal),
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> ReleaseOut:
    return releases.end_release(
        connection,
        organization_id,
        assessment_id,
        context.principal.id,
    )


@router.get(
    "/{organization_id}/assessments",
    response_model=ReleasePageOut,
    summary="List released assessments with bounded pagination",
)
def list_assessments(
    organization_id: str,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    status: Optional[ReleaseStatus] = Query(None),
    limit: int = Query(DEFAULT_PAGE_SIZE, ge=1),
    cursor: Optional[str] = Query(None),
) -> ReleasePageOut:
    return releases.list_releases(
        connection,
        organization_id,
        status=status,
        limit=limit,
        cursor=cursor,
    )


@router.get(
    "/{organization_id}/assessments/{assessment_id}",
    response_model=ReleaseDetailOut,
    summary="Read a release with its current immutable version snapshot",
)
def get_assessment(
    organization_id: str,
    assessment_id: str,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
) -> ReleaseDetailOut:
    return releases.get_release(connection, organization_id, assessment_id)
