"""Question bank storage and validation for authoring drafts (CAST-54).

Question positions are strict contiguous 1..n sequences owned by this
service: creation appends, deletion renumbers, and reorder applies the
full ordered id list atomically. Question ids are stable UUIDs preserved
across reorder so CAST-40 can trace released content back to drafts.
"""

from __future__ import annotations

import sqlite3
import uuid

from backend.app.core.auth import isoformat, utc_now
from backend.app.core.database import transaction
from backend.app.core.errors import ApiError
from backend.app.domains.authoring.schemas import QuestionIn, QuestionUpdateIn

STALE_REVISION = "stale_draft_revision"
NOT_FOUND = "not_found"
VALIDATION = "validation_error"

_RUBRIC_REORDER_OFFSET = 100000


def _question_row(connection: sqlite3.Connection, organization_id: str, question_id: str):
    row = connection.execute(
        "SELECT * FROM authoring_questions"
        " WHERE organization_id = ? AND id = ?",
        (organization_id, question_id),
    ).fetchone()
    return row


def _require_draft(connection: sqlite3.Connection, organization_id: str, draft_id: str):
    row = connection.execute(
        "SELECT id FROM authoring_drafts"
        " WHERE organization_id = ? AND id = ?",
        (organization_id, draft_id),
    ).fetchone()
    if row is None:
        raise ApiError(404, NOT_FOUND, "Draft was not found in this workspace.")
    return row


def list_question_rows(
    connection: sqlite3.Connection,
    organization_id: str,
    draft_id: str,
):
    """Return ordered question rows for a draft (tenant-scoped)."""
    return connection.execute(
        "SELECT * FROM authoring_questions"
        " WHERE organization_id = ? AND draft_id = ?"
        " ORDER BY position",
        (organization_id, draft_id),
    ).fetchall()


def criterion_payload(
    connection: sqlite3.Connection,
    organization_id: str,
    question_id: str,
):
    """Return rubric criteria with ordered levels for one question."""
    criteria = connection.execute(
        "SELECT * FROM authoring_rubric_criteria"
        " WHERE organization_id = ? AND question_id = ?"
        " ORDER BY position",
        (organization_id, question_id),
    ).fetchall()
    payload = []
    for criterion in criteria:
        levels = connection.execute(
            "SELECT * FROM authoring_rubric_levels"
            " WHERE organization_id = ? AND criterion_id = ?"
            " ORDER BY position",
            (organization_id, criterion["id"]),
        ).fetchall()
        payload.append(
            {
                "id": criterion["id"],
                "label": criterion["label"],
                "description": criterion["description"],
                "position": criterion["position"],
                "levels": [
                    {
                        "id": level["id"],
                        "max_points": level["max_points"],
                        "description": level["description"],
                        "position": level["position"],
                    }
                    for level in levels
                ],
            }
        )
    return payload


def question_payload(
    connection: sqlite3.Connection,
    organization_id: str,
    row: sqlite3.Row,
):
    """Serialize one question row with its rubric for API responses."""
    return {
        "id": row["id"],
        "question_type": row["question_type"],
        "prompt": row["prompt"],
        "position": row["position"],
        "points_max": row["points_max"],
        "requirements": row["requirements"],
        "ai_policy_enabled": bool(row["ai_policy_enabled"]),
        "rubric": criterion_payload(connection, organization_id, row["id"]),
    }


def _validate_rubric(points_max: int, rubric: list) -> None:
    """Criterion level maxima must fit inside the question's points budget."""
    for criterion in rubric:
        for level in criterion["levels"]:
            if level["max_points"] > points_max:
                raise ApiError(
                    422,
                    VALIDATION,
                    "Rubric level maxima cannot exceed the question points.",
                )


def _replace_rubric(
    connection: sqlite3.Connection,
    organization_id: str,
    question_id: str,
    rubric,
) -> None:
    now = isoformat(utc_now())
    connection.execute(
        "DELETE FROM authoring_rubric_levels WHERE organization_id = ? AND criterion_id IN"
        " (SELECT id FROM authoring_rubric_criteria"
        " WHERE organization_id = ? AND question_id = ?)",
        (organization_id, organization_id, question_id),
    )
    connection.execute(
        "DELETE FROM authoring_rubric_criteria"
        " WHERE organization_id = ? AND question_id = ?",
        (organization_id, question_id),
    )
    for criterion_position, criterion in enumerate(rubric, start=1):
        criterion_id = str(uuid.uuid4())
        connection.execute(
            "INSERT INTO authoring_rubric_criteria"
            " (organization_id, id, question_id, label, description,"
            " position, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                organization_id,
                criterion_id,
                question_id,
                criterion["label"],
                criterion["description"],
                criterion_position,
                now,
            ),
        )
        for level_position, level in enumerate(criterion["levels"], start=1):
            connection.execute(
                "INSERT INTO authoring_rubric_levels"
                " (organization_id, id, criterion_id, max_points, description,"
                " position)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (
                    organization_id,
                    str(uuid.uuid4()),
                    criterion_id,
                    level["max_points"],
                    level["description"],
                    level_position,
                ),
            )


def create_question(
    connection: sqlite3.Connection,
    organization_id: str,
    draft_id: str,
    body: QuestionIn,
):
    """Append a validated question at the end of the draft's sequence."""
    _require_draft(connection, organization_id, draft_id)
    rubric_payload = [criterion.model_dump() for criterion in body.rubric]
    _validate_rubric(body.points_max, rubric_payload)
    with transaction(connection) as active:
        last = active.execute(
            "SELECT COALESCE(MAX(position), 0) AS max_position"
            " FROM authoring_questions"
            " WHERE organization_id = ? AND draft_id = ?",
            (organization_id, draft_id),
        ).fetchone()
        question_id = str(uuid.uuid4())
        now = isoformat(utc_now())
        active.execute(
            "INSERT INTO authoring_questions"
            " (organization_id, id, draft_id, question_type, prompt, position,"
            " points_max, requirements, ai_policy_enabled, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                organization_id,
                question_id,
                draft_id,
                body.question_type,
                body.prompt,
                last["max_position"] + 1,
                body.points_max,
                body.requirements,
                int(body.ai_policy_enabled),
                now,
                now,
            ),
        )
        _replace_rubric(active, organization_id, question_id, rubric_payload)
    row = _question_row(connection, organization_id, question_id)
    return question_payload(connection, organization_id, row)


def update_question(
    connection: sqlite3.Connection,
    organization_id: str,
    draft_id: str,
    question_id: str,
    body: QuestionUpdateIn,
):
    """Apply a partial update; rubric maxima are revalidated as a whole."""
    row = _question_row(connection, organization_id, question_id)
    if row is None or row["draft_id"] != draft_id:
        raise ApiError(404, NOT_FOUND, "Question was not found in this draft.")
    merged = body.model_dump(exclude_unset=True)
    points_max = merged.get("points_max", row["points_max"])
    if "rubric" in merged and merged["rubric"] is not None:
        effective_rubric = merged["rubric"]
    else:
        # Revalidate stored rubric levels when only the budget changes.
        effective_rubric = criterion_payload(
            connection, organization_id, question_id
        )
    _validate_rubric(points_max, effective_rubric)
    question_type = merged.get("question_type", row["question_type"])
    prompt = merged.get("prompt", row["prompt"])
    with transaction(connection) as active:
        active.execute(
            "UPDATE authoring_questions SET question_type = ?, prompt = ?,"
            " points_max = ?, requirements = ?, ai_policy_enabled = ?,"
            " updated_at = ?"
            " WHERE organization_id = ? AND id = ?",
            (
                question_type,
                prompt,
                points_max,
                merged.get("requirements", row["requirements"]),
                int(
                    merged.get(
                        "ai_policy_enabled",
                        bool(row["ai_policy_enabled"]),
                    )
                ),
                isoformat(utc_now()),
                organization_id,
                question_id,
            ),
        )
        if merged.get("rubric") is not None:
            _replace_rubric(active, organization_id, question_id, merged["rubric"])
    updated = _question_row(connection, organization_id, question_id)
    return question_payload(connection, organization_id, updated)


def delete_question(
    connection: sqlite3.Connection,
    organization_id: str,
    draft_id: str,
    question_id: str,
) -> None:
    """Remove a question and renumber the remaining positions atomically."""
    row = _question_row(connection, organization_id, question_id)
    if row is None or row["draft_id"] != draft_id:
        raise ApiError(404, NOT_FOUND, "Question was not found in this draft.")
    with transaction(connection) as active:
        active.execute(
            "DELETE FROM authoring_rubric_levels WHERE organization_id = ? AND criterion_id IN"
            " (SELECT id FROM authoring_rubric_criteria"
            " WHERE organization_id = ? AND question_id = ?)",
            (organization_id, organization_id, question_id),
        )
        active.execute(
            "DELETE FROM authoring_rubric_criteria"
            " WHERE organization_id = ? AND question_id = ?",
            (organization_id, question_id),
        )
        active.execute(
            "DELETE FROM authoring_questions"
            " WHERE organization_id = ? AND id = ?",
            (organization_id, question_id),
        )
        _renumber(active, organization_id, draft_id)


def reorder_questions(
    connection: sqlite3.Connection,
    organization_id: str,
    draft_id: str,
    question_ids: list,
) -> list:
    """Apply the full ordered id list atomically; ids must match the draft."""
    existing = list_question_rows(connection, organization_id, draft_id)
    if sorted(question_ids) != sorted(row["id"] for row in existing):
        raise ApiError(
            422,
            VALIDATION,
            "Reorder must list every question in the draft exactly once.",
        )
    order = {question_id: position for position, question_id in enumerate(question_ids, start=1)}
    with transaction(connection) as active:
        # Two-phase update avoids transient UNIQUE (draft, position) clashes.
        active.execute(
            "UPDATE authoring_questions SET position = position + ?"
            " WHERE organization_id = ? AND draft_id = ?",
            (_RUBRIC_REORDER_OFFSET, organization_id, draft_id),
        )
        for question_id, position in order.items():
            active.execute(
                "UPDATE authoring_questions SET position = ?, updated_at = ?"
                " WHERE organization_id = ? AND id = ?",
                (position, isoformat(utc_now()), organization_id, question_id),
            )
    return [
        question_payload(connection, organization_id, row)
        for row in list_question_rows(connection, organization_id, draft_id)
    ]


def _renumber(connection: sqlite3.Connection, organization_id: str, draft_id: str) -> None:
    rows = list_question_rows(connection, organization_id, draft_id)
    for position, row in enumerate(rows, start=1):
        connection.execute(
            "UPDATE authoring_questions SET position = ? WHERE organization_id = ? AND id = ?",
            (position, organization_id, row["id"]),
        )
