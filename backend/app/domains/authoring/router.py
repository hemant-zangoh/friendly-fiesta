"""Assessment authoring endpoints (CAST-54).

Scoped draft CRUD, question-bank sequencing, and the validated read-only
snapshot that CAST-40 consumes for release. Publication and immutable
versioning are not exposed here. Every route is tenant-scoped through the
``organization_id`` path segment and requires an authenticated recruiter
membership; mutating routes also pass the shared-origin CSRF check.
"""

from __future__ import annotations

import sqlite3
from typing import List

from fastapi import APIRouter, Depends, Request

from backend.app.core.auth import AuthContext
from backend.app.core.deps import (
    current_principal,
    get_connection,
    require_same_origin,
)
from backend.app.core.errors import ApiError
from backend.app.domains.authoring.drafts import service as drafts
from backend.app.domains.authoring.questions import service as questions
from backend.app.domains.authoring.release.router import router as release_router
from backend.app.domains.authoring.schemas import (
    DraftCreateIn,
    DraftDetailOut,
    DraftOut,
    DraftUpdateIn,
    QuestionIn,
    QuestionOrderIn,
    QuestionOut,
    QuestionUpdateIn,
    SnapshotOut,
)

router = APIRouter(prefix="/authoring", tags=["authoring"])

# CAST-40 lifecycle actions (publish/schedule/end) mount under this router.
router.include_router(release_router)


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
    "/{organization_id}/drafts",
    status_code=201,
    response_model=DraftOut,
    summary="Create an assessment authoring draft",
)
def create_draft(
    organization_id: str,
    body: DraftCreateIn,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> DraftOut:
    return drafts.create_draft(connection, organization_id, body)


@router.get(
    "/{organization_id}/drafts",
    response_model=List[DraftOut],
    summary="List the workspace's authoring drafts",
)
def list_drafts(
    organization_id: str,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
) -> List[DraftOut]:
    return drafts.list_drafts(connection, organization_id)


@router.get(
    "/{organization_id}/drafts/{draft_id}",
    response_model=DraftDetailOut,
    summary="Read a draft with its ordered question bank",
)
def get_draft(
    organization_id: str,
    draft_id: str,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
) -> DraftDetailOut:
    return drafts.get_draft(connection, organization_id, draft_id)


@router.put(
    "/{organization_id}/drafts/{draft_id}",
    response_model=DraftDetailOut,
    summary="Update draft details with optimistic revision protection",
)
def update_draft(
    organization_id: str,
    draft_id: str,
    body: DraftUpdateIn,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> DraftDetailOut:
    return drafts.update_draft(connection, organization_id, draft_id, body)


@router.delete(
    "/{organization_id}/drafts/{draft_id}",
    status_code=204,
    summary="Delete an authoring draft",
)
def delete_draft(
    organization_id: str,
    draft_id: str,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> None:
    drafts.delete_draft(connection, organization_id, draft_id)


@router.get(
    "/{organization_id}/drafts/{draft_id}/snapshot",
    response_model=SnapshotOut,
    summary="Validated read-only snapshot for the CAST-40 release handoff",
)
def get_snapshot(
    organization_id: str,
    draft_id: str,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
) -> SnapshotOut:
    return drafts.build_snapshot(connection, organization_id, draft_id)


@router.post(
    "/{organization_id}/drafts/{draft_id}/questions",
    status_code=201,
    response_model=QuestionOut,
    summary="Append a validated question to the draft bank",
)
def create_question(
    organization_id: str,
    draft_id: str,
    body: QuestionIn,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> QuestionOut:
    return questions.create_question(connection, organization_id, draft_id, body)


@router.put(
    "/{organization_id}/drafts/{draft_id}/questions/order",
    response_model=List[QuestionOut],
    summary="Reorder the question bank with a stable full id list",
)
def reorder_questions(
    organization_id: str,
    draft_id: str,
    body: QuestionOrderIn,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> List[QuestionOut]:
    return questions.reorder_questions(
        connection, organization_id, draft_id, body.question_ids
    )


@router.put(
    "/{organization_id}/drafts/{draft_id}/questions/{question_id}",
    response_model=QuestionOut,
    summary="Update a question, its rubric, and its AI policy flag",
)
def update_question(
    organization_id: str,
    draft_id: str,
    question_id: str,
    body: QuestionUpdateIn,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> QuestionOut:
    return questions.update_question(
        connection, organization_id, draft_id, question_id, body
    )


@router.delete(
    "/{organization_id}/drafts/{draft_id}/questions/{question_id}",
    status_code=204,
    summary="Delete a question and renumber the sequence",
)
def delete_question(
    organization_id: str,
    draft_id: str,
    question_id: str,
    _member=Depends(require_workspace_recruiter),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> None:
    questions.delete_question(connection, organization_id, draft_id, question_id)
