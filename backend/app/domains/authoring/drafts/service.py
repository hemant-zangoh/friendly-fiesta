"""Draft storage, details validation, and release handoff snapshot (CAST-54).

Drafts are tenant-scoped authoring state owned by this ticket. Updates are
optimistic: the client must send the current ``revision`` and stale writes
are rejected with 409. Publication, immutable versions, and any mutation of
active assessments stay with CAST-40; this service never touches the
released assessment tables from 0001.
"""

from __future__ import annotations

import sqlite3
import uuid

from backend.app.core.auth import isoformat, utc_now
from backend.app.core.database import transaction
from backend.app.core.errors import ApiError
from backend.app.domains.authoring.questions import service as questions
from backend.app.domains.authoring.schemas import DraftCreateIn, DraftUpdateIn

NOT_FOUND = "not_found"
STALE_REVISION = "stale_draft_revision"
VALIDATION = "validation_error"


def _draft_row(connection: sqlite3.Connection, organization_id: str, draft_id: str):
    return connection.execute(
        "SELECT * FROM authoring_drafts"
        " WHERE organization_id = ? AND id = ?",
        (organization_id, draft_id),
    ).fetchone()


def _require_draft(connection: sqlite3.Connection, organization_id: str, draft_id: str):
    row = _draft_row(connection, organization_id, draft_id)
    if row is None:
        raise ApiError(404, NOT_FOUND, "Draft was not found in this workspace.")
    return row


def _draft_payload(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "organization_id": row["organization_id"],
        "title": row["title"],
        "description": row["description"],
        "duration_minutes": row["duration_minutes"],
        "scheduled_at": row["scheduled_at"],
        "score_threshold": row["score_threshold"],
        "revision": row["revision"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _total_points(rows) -> int:
    return sum(row["points_max"] for row in rows)


def _detail_payload(connection: sqlite3.Connection, organization_id: str, draft_row):
    question_rows = questions.list_question_rows(
        connection, organization_id, draft_row["id"]
    )
    payload = _draft_payload(draft_row)
    payload["questions"] = [
        questions.question_payload(connection, organization_id, row)
        for row in question_rows
    ]
    payload["total_points"] = _total_points(question_rows)
    return payload


def _validate_threshold(score_threshold: int, total_points: int) -> None:
    if score_threshold > total_points:
        raise ApiError(
            422,
            VALIDATION,
            "Score threshold cannot exceed the total question points.",
        )


def list_drafts(connection: sqlite3.Connection, organization_id: str):
    rows = connection.execute(
        "SELECT * FROM authoring_drafts"
        " WHERE organization_id = ? AND status = 'draft'"
        " ORDER BY updated_at DESC, id",
        (organization_id,),
    ).fetchall()
    return [_draft_payload(row) for row in rows]


def get_draft(connection: sqlite3.Connection, organization_id: str, draft_id: str):
    return _detail_payload(
        connection, organization_id, _require_draft(connection, organization_id, draft_id)
    )


def create_draft(connection: sqlite3.Connection, organization_id: str, body: DraftCreateIn):
    """Create a fresh draft; thresholds are revalidated once questions exist."""
    draft_id = str(uuid.uuid4())
    now = isoformat(utc_now())
    with transaction(connection) as active:
        active.execute(
            "INSERT INTO authoring_drafts"
            " (organization_id, id, title, description, duration_minutes,"
            " scheduled_at, score_threshold, revision, status, created_at,"
            " updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, 1, 'draft', ?, ?)",
            (
                organization_id,
                draft_id,
                body.title,
                body.description,
                body.duration_minutes,
                body.scheduled_at,
                body.score_threshold,
                now,
                now,
            ),
        )
    return _draft_payload(_require_draft(connection, organization_id, draft_id))


def update_draft(
    connection: sqlite3.Connection,
    organization_id: str,
    draft_id: str,
    body: DraftUpdateIn,
):
    """Apply details changes only when the supplied revision is current."""
    row = _require_draft(connection, organization_id, draft_id)
    if row["revision"] != body.revision:
        raise ApiError(
            409,
            STALE_REVISION,
            "The draft changed since it was loaded. Reload and retry.",
        )
    question_rows = questions.list_question_rows(connection, organization_id, draft_id)
    _validate_threshold(body.score_threshold, _total_points(question_rows))
    now = isoformat(utc_now())
    with transaction(connection) as active:
        active.execute(
            "UPDATE authoring_drafts SET title = ?, description = ?,"
            " duration_minutes = ?, scheduled_at = ?, score_threshold = ?,"
            " revision = revision + 1, updated_at = ?"
            " WHERE organization_id = ? AND id = ? AND revision = ?",
            (
                body.title,
                body.description,
                body.duration_minutes,
                body.scheduled_at,
                body.score_threshold,
                now,
                organization_id,
                draft_id,
                body.revision,
            ),
        )
    return _detail_payload(connection, organization_id, _require_draft(connection, organization_id, draft_id))


def delete_draft(connection: sqlite3.Connection, organization_id: str, draft_id: str) -> None:
    """Delete a draft and its authored questions/rubrics; released content is untouched."""
    _require_draft(connection, organization_id, draft_id)
    question_rows = questions.list_question_rows(connection, organization_id, draft_id)
    with transaction(connection) as active:
        for row in question_rows:
            active.execute(
                "DELETE FROM authoring_rubric_levels WHERE organization_id = ? AND criterion_id IN"
                " (SELECT id FROM authoring_rubric_criteria"
                " WHERE organization_id = ? AND question_id = ?)",
                (organization_id, organization_id, row["id"]),
            )
            active.execute(
                "DELETE FROM authoring_rubric_criteria"
                " WHERE organization_id = ? AND question_id = ?",
                (organization_id, row["id"]),
            )
        active.execute(
            "DELETE FROM authoring_questions"
            " WHERE organization_id = ? AND draft_id = ?",
            (organization_id, draft_id),
        )
        active.execute(
            "DELETE FROM authoring_drafts"
            " WHERE organization_id = ? AND id = ?",
            (organization_id, draft_id),
        )


def build_snapshot(connection: sqlite3.Connection, organization_id: str, draft_id: str):
    """Validated read-only handoff for CAST-40 release; never publishes."""
    draft_row = _require_draft(connection, organization_id, draft_id)
    question_rows = questions.list_question_rows(
        connection, organization_id, draft_id
    )
    total_points = _total_points(question_rows)
    if draft_row["score_threshold"] > total_points:
        raise ApiError(
            409,
            VALIDATION,
            "Score threshold exceeds the total question points; fix the draft before release.",
        )
    return {
        "draft_id": draft_row["id"],
        "revision": draft_row["revision"],
        "title": draft_row["title"],
        "description": draft_row["description"],
        "duration_minutes": draft_row["duration_minutes"],
        "scheduled_at": draft_row["scheduled_at"],
        "score_threshold": draft_row["score_threshold"],
        "total_points": total_points,
        "questions": [
            questions.question_payload(connection, organization_id, row)
            for row in question_rows
        ],
    }
