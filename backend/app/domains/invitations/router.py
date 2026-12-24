"""Candidate invitation endpoints (CAST-29).

Recruiter lifecycle controls (list/create/bulk/resend/remind/revoke) are
tenant-scoped through the ``organization_id`` path segment and require an
authenticated recruiter membership; mutating routes also pass the
shared-origin CSRF check. Candidate accept is authenticated but
membership-free: the invitation token must match an invitation in this
workspace and the signed-in account's verified email must match the invited
email. Every accept failure path returns one generic 410
``invitation_unavailable`` so unrelated account data is never revealed.
"""

from __future__ import annotations

import sqlite3
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request

from backend.app.core.auth import AuthContext
from backend.app.core.deps import (
    current_principal,
    get_connection,
    require_same_origin,
)
from backend.app.core.errors import ApiError
from backend.app.core.pagination import DEFAULT_PAGE_SIZE
from backend.app.domains.invitations import service
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter(prefix="/invitations", tags=["invitations"])

AssessmentId = Field(min_length=1, max_length=64)
Email = Field(min_length=3, max_length=254)
GroupLabel = Field(default="", max_length=120)
IsoTimestamp = Field(default=None, min_length=10, max_length=40)


class InvitationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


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


class InvitationCreateIn(InvitationModel):
    assessment_id: str = AssessmentId
    candidate_email: str = Email
    group_label: str = GroupLabel
    expires_at: Optional[str] = Field(
        default=None, min_length=10, max_length=40
    )


class BulkCandidateIn(InvitationModel):
    email: str = Email
    group_label: str = GroupLabel


class BulkCreateIn(InvitationModel):
    assessment_id: str = AssessmentId
    expires_at: Optional[str] = Field(
        default=None, min_length=10, max_length=40
    )
    candidates: List[BulkCandidateIn] = Field(min_length=1, max_length=50)


class AcceptIn(InvitationModel):
    token: str = Field(min_length=10, max_length=200)


class InvitationOut(InvitationModel):
    id: str
    organization_id: str
    assessment_id: str
    release_version: int
    candidate_email: str
    candidate_user_id: Optional[str]
    group_label: str
    status: str
    delivery_state: str
    expires_at: Optional[str]
    last_reminded_at: Optional[str]
    accepted_at: Optional[str]
    revoked_at: Optional[str]
    token_rotations: int
    created_at: str
    updated_at: str


class IssuedInvitationOut(InvitationOut):
    """One-time delivery of the plaintext token; never persisted or logged."""

    token: str


class BulkItemResult(InvitationModel):
    candidate_email: str
    status: str
    reason: Optional[str]
    invitation_id: Optional[str] = None
    token: Optional[str] = None


class BulkResultOut(InvitationModel):
    items: List[BulkItemResult]
    created: int
    duplicates: int
    failed: int


class InvitationPageOut(InvitationModel):
    items: List[InvitationOut]
    limit: int
    next_cursor: Optional[str]


@router.get(
    "/{organization_id}/invitations",
    response_model=InvitationPageOut,
    summary="List the workspace's candidate invitations",
)
def list_invitations(
    organization_id: str,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    assessment_id: Optional[str] = Query(None),
    limit: int = Query(DEFAULT_PAGE_SIZE, ge=1),
    cursor: Optional[str] = Query(None),
):
    return service.list_invitations(
        connection,
        organization_id,
        assessment_id=assessment_id,
        limit=limit,
        cursor=cursor,
    )


@router.post(
    "/{organization_id}/invitations",
    status_code=201,
    response_model=IssuedInvitationOut,
    summary="Issue one candidate invitation and return its token once",
)
def create_invitation(
    organization_id: str,
    body: InvitationCreateIn,
    context: AuthContext = Depends(current_principal),
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    payload, token = service.create_invitation(
        connection,
        organization_id,
        body.assessment_id,
        body.candidate_email,
        context.principal.id,
        group_label=body.group_label,
        expires_at=body.expires_at,
    )
    return {**payload, "token": token}


@router.post(
    "/{organization_id}/invitations/bulk",
    response_model=BulkResultOut,
    summary="Issue invitations per candidate with partial-success semantics",
)
def bulk_create_invitations(
    organization_id: str,
    body: BulkCreateIn,
    context: AuthContext = Depends(current_principal),
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    items = service.bulk_create_invitations(
        connection,
        organization_id,
        body.assessment_id,
        [candidate.model_dump() for candidate in body.candidates],
        context.principal.id,
        expires_at=body.expires_at,
    )
    return {
        "items": items,
        "created": sum(1 for item in items if item["status"] == "created"),
        "duplicates": sum(1 for item in items if item["status"] == "duplicate"),
        "failed": sum(1 for item in items if item["status"] == "failed"),
    }


@router.post(
    "/{organization_id}/invitations/accept",
    response_model=InvitationOut,
    summary="Accept an invitation by token; failures are one safe result",
)
def accept_invitation(
    organization_id: str,
    body: AcceptIn,
    context: AuthContext = Depends(current_principal),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    return service.accept_invitation(
        connection,
        organization_id,
        body.token,
        context.principal.email,
        context.principal.id,
    )


@router.post(
    "/{organization_id}/invitations/{invitation_id}/resend",
    response_model=IssuedInvitationOut,
    summary="Rotate the invitation token and return the new token once",
)
def resend_invitation(
    organization_id: str,
    invitation_id: str,
    context: AuthContext = Depends(current_principal),
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    payload, token = service.resend_invitation(
        connection, organization_id, invitation_id, context.principal.id
    )
    return {**payload, "token": token}


@router.post(
    "/{organization_id}/invitations/{invitation_id}/remind",
    response_model=InvitationOut,
    summary="Record a reminder delivery intent without rotating the token",
)
def remind_invitation(
    organization_id: str,
    invitation_id: str,
    context: AuthContext = Depends(current_principal),
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    return service.remind_invitation(
        connection, organization_id, invitation_id, context.principal.id
    )


@router.post(
    "/{organization_id}/invitations/{invitation_id}/revoke",
    response_model=InvitationOut,
    summary="Revoke an invitation so it can no longer be accepted",
)
def revoke_invitation(
    organization_id: str,
    invitation_id: str,
    context: AuthContext = Depends(current_principal),
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    return service.revoke_invitation(
        connection, organization_id, invitation_id, context.principal.id
    )
