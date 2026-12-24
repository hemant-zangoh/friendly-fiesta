"""Immutable assessment release lifecycle (CAST-40).

Publishing snapshots a validated draft into the foundation
``assessments``/``assessment_versions`` tables from 0001 and never mutates
released content: later draft revisions publish as new immutable versions.
Lifecycle transitions are audited into ``audit_events``. Scheduled releases
are evaluated lazily on read because no background worker exists.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import List, Optional

from backend.app.core.auth import isoformat, parse_isoformat, utc_now
from backend.app.core.database import transaction
from backend.app.core.errors import ApiError
from backend.app.core.pagination import (
    DEFAULT_PAGE_SIZE,
    clamp_limit,
    decode_cursor,
    encode_cursor,
)
from backend.app.domains.authoring.drafts import service as drafts
from backend.app.domains.authoring.schemas import PublishIn

NOT_FOUND = "not_found"
STALE_REVISION = "stale_draft_revision"
VALIDATION = "validation_error"
CONFLICT = "release_conflict"

ASSESSMENT_SUBJECT = "assessment"


def _now() -> str:
    return isoformat(utc_now())


def _require_release(
    connection: sqlite3.Connection, organization_id: str, assessment_id: str
):
    row = connection.execute(
        "SELECT * FROM assessments WHERE organization_id = ? AND id = ?",
        (organization_id, assessment_id),
    ).fetchone()
    if row is None:
        raise ApiError(404, NOT_FOUND, "Assessment not found.")
    return row


def _latest_version(
    connection: sqlite3.Connection, organization_id: str, assessment_id: str
):
    return connection.execute(
        "SELECT * FROM assessment_versions"
        " WHERE organization_id = ? AND assessment_id = ?"
        " ORDER BY version_number DESC LIMIT 1",
        (organization_id, assessment_id),
    ).fetchone()


def _audit(
    connection: sqlite3.Connection,
    organization_id: str,
    actor_user_id: Optional[str],
    subject_id: str,
    action: str,
    outcome: str,
    occurred_at: str,
) -> None:
    connection.execute(
        "INSERT INTO audit_events"
        " (organization_id, id, actor_user_id, subject_type, subject_id,"
        " action, outcome, occurred_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            organization_id,
            str(uuid.uuid4()),
            actor_user_id,
            ASSESSMENT_SUBJECT,
            subject_id,
            action,
            outcome,
            occurred_at,
        ),
    )


def _release_payload(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "organization_id": row["organization_id"],
        "draft_id": row["draft_id"],
        "title": row["title"],
        "status": row["status"],
        "current_version": row["current_version"],
        "scheduled_at": row["scheduled_at"],
        "ended_at": row["ended_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _validate_preconditions(snapshot: dict) -> None:
    """Release preconditions beyond the draft snapshot's own validation."""
    questions = snapshot["questions"]
    if not questions:
        raise ApiError(
            409,
            VALIDATION,
            "An assessment needs at least one question before it can be released.",
        )
    positions = [question["position"] for question in questions]
    if positions != list(range(1, len(positions) + 1)):
        raise ApiError(
            409,
            VALIDATION,
            "Question positions must be contiguous 1..n before release.",
        )
    if snapshot["score_threshold"] > snapshot["total_points"]:
        raise ApiError(
            409,
            VALIDATION,
            "Score threshold exceeds the total question points; fix the draft"
            " before release.",
        )


def _schedule_state(raw: Optional[str]) -> str:
    """Return ``scheduled`` when a future release time is set, else published."""
    if raw is None:
        return "published"
    try:
        scheduled = parse_isoformat(raw)
    except ValueError:
        raise ApiError(
            422,
            VALIDATION,
            "scheduled_at must be an ISO-8601 timestamp.",
        )
    if scheduled.tzinfo is None:
        raise ApiError(
            422,
            VALIDATION,
            "scheduled_at must include a timezone offset.",
        )
    if scheduled <= utc_now():
        raise ApiError(
            409,
            VALIDATION,
            "scheduled_at must be in the future at publish time.",
        )
    return "scheduled"


def _promote_due_scheduled(
    connection: sqlite3.Connection, organization_id: str
) -> None:
    """Lazily flip scheduled releases whose time has arrived; no worker runs."""
    now = utc_now()
    due_rows = connection.execute(
        "SELECT id, scheduled_at FROM assessments"
        " WHERE organization_id = ? AND status = 'scheduled'"
        " AND scheduled_at IS NOT NULL",
        (organization_id,),
    ).fetchall()
    with transaction(connection) as active:
        for row in due_rows:
            try:
                scheduled = parse_isoformat(row["scheduled_at"])
            except ValueError:
                continue
            if scheduled.tzinfo is None or scheduled > now:
                continue
            active.execute(
                "UPDATE assessments SET status = 'published', updated_at = ?"
                " WHERE organization_id = ? AND id = ? AND status = 'scheduled'",
                (isoformat(now), organization_id, row["id"]),
            )
            _audit(
                active,
                organization_id,
                None,
                row["id"],
                "assessment.auto_publish",
                "success",
                isoformat(now),
            )


def publish(
    connection: sqlite3.Connection,
    organization_id: str,
    draft_id: str,
    body: PublishIn,
    actor_user_id: str,
) -> dict:
    """Atomically validate, revision-check, snapshot, and publish a draft.

    The first publish creates the assessment at version 1; every later
    publish of the same draft appends the next immutable version. The draft
    revision is consumed so a stale publisher cannot double-publish.
    """
    snapshot = drafts.build_snapshot(connection, organization_id, draft_id)
    _validate_preconditions(snapshot)
    initial_status = _schedule_state(snapshot["scheduled_at"])
    now = _now()
    with transaction(connection) as active:
        consumed = active.execute(
            "UPDATE authoring_drafts SET revision = revision + 1, updated_at = ?"
            " WHERE organization_id = ? AND id = ? AND revision = ?",
            (now, organization_id, draft_id, body.revision),
        )
        if consumed.rowcount == 0:
            raise ApiError(
                409,
                STALE_REVISION,
                "The draft changed since it was loaded. Reload and retry.",
            )
        existing = active.execute(
            "SELECT * FROM assessments WHERE organization_id = ? AND draft_id = ?",
            (organization_id, draft_id),
        ).fetchone()
        content = json.dumps(snapshot, sort_keys=True)
        if existing is None:
            assessment_id = str(uuid.uuid4())
            version_number = 1
            active.execute(
                "INSERT INTO assessments"
                " (organization_id, id, title, status, current_version,"
                " draft_id, scheduled_at, ended_at, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, 1, ?, ?, NULL, ?, ?)",
                (
                    organization_id,
                    assessment_id,
                    snapshot["title"],
                    initial_status,
                    draft_id,
                    snapshot["scheduled_at"],
                    now,
                    now,
                ),
            )
        else:
            assessment_id = existing["id"]
            version_number = existing["current_version"] + 1
            active.execute(
                "UPDATE assessments SET title = ?, status = ?, current_version = ?,"
                " scheduled_at = ?, ended_at = NULL, updated_at = ?"
                " WHERE organization_id = ? AND id = ?",
                (
                    snapshot["title"],
                    initial_status,
                    version_number,
                    snapshot["scheduled_at"],
                    now,
                    organization_id,
                    assessment_id,
                ),
            )
        active.execute(
            "INSERT INTO assessment_versions"
            " (organization_id, id, assessment_id, version_number, content,"
            " created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                organization_id,
                str(uuid.uuid4()),
                assessment_id,
                version_number,
                content,
                now,
            ),
        )
        action = (
            "assessment.schedule" if initial_status == "scheduled"
            else "assessment.publish"
        )
        _audit(
            active,
            organization_id,
            actor_user_id,
            assessment_id,
            action,
            "success",
            now,
        )
    payload = _release_payload(_require_release(connection, organization_id, assessment_id))
    payload["snapshot"] = snapshot
    return payload


def end_release(
    connection: sqlite3.Connection,
    organization_id: str,
    assessment_id: str,
    actor_user_id: str,
) -> dict:
    """End a release irreversibly; pinned attempts keep their immutable version."""
    row = _require_release(connection, organization_id, assessment_id)
    if row["status"] == "ended":
        raise ApiError(
            409,
            CONFLICT,
            "This assessment release has already ended.",
        )
    now = _now()
    with transaction(connection) as active:
        changed = active.execute(
            "UPDATE assessments SET status = 'ended', ended_at = ?, updated_at = ?"
            " WHERE organization_id = ? AND id = ? AND status != 'ended'",
            (now, now, organization_id, assessment_id),
        )
        if changed.rowcount == 0:
            raise ApiError(
                409,
                CONFLICT,
                "This assessment release has already ended.",
            )
        _audit(
            active,
            organization_id,
            actor_user_id,
            assessment_id,
            "assessment.end",
            "success",
            now,
        )
    return _release_payload(_require_release(connection, organization_id, assessment_id))


def list_releases(
    connection: sqlite3.Connection,
    organization_id: str,
    status: Optional[str] = None,
    limit: int = DEFAULT_PAGE_SIZE,
    cursor: Optional[str] = None,
) -> dict:
    """Bounded list of released assessments, newest scheduling state first."""
    _promote_due_scheduled(connection, organization_id)
    page_size = clamp_limit(limit)
    query = "SELECT * FROM assessments WHERE organization_id = ?"
    params: List[object] = [organization_id]
    if status is not None:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY id"
    row_ids = [
        row["id"]
        for row in connection.execute(query, tuple(params)).fetchall()
    ]
    if cursor is not None:
        after = decode_cursor(cursor)
        row_ids = [row_id for row_id in row_ids if row_id > after]
    page_ids = row_ids[:page_size]
    next_cursor = encode_cursor(page_ids[-1]) if len(row_ids) > page_size else None
    items = [
        _release_payload(_require_release(connection, organization_id, row_id))
        for row_id in page_ids
    ]
    return {"items": items, "limit": page_size, "next_cursor": next_cursor}


def get_release(
    connection: sqlite3.Connection,
    organization_id: str,
    assessment_id: str,
) -> dict:
    """Detail payload with the current immutable version snapshot."""
    _promote_due_scheduled(connection, organization_id)
    row = _require_release(connection, organization_id, assessment_id)
    payload = _release_payload(row)
    version = _latest_version(connection, organization_id, assessment_id)
    payload["snapshot"] = json.loads(version["content"]) if version is not None else None
    return payload
