"""Candidate consent, device readiness, and practice state (CAST-25).

Owns the pre-attempt states for one accepted invitation: consent against a
revision, the device/environment check result, non-scored practice
completion, and the recorded start authorization. Readiness never starts an
attempt clock and never creates an attempt; the Start action is authorized
here only and the session handoff to the scored attempt lands with CAST-55.

Every probe resolves the invitation first: an unknown invitation is 404, an
invitation belonging to another account is a generic 403, and revoked,
expired, unaccepted, or ended-release invitations all return the same
generic 410 so no account data is revealed.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Optional

from backend.app.core.auth import parse_isoformat, utc_now
from backend.app.core.database import transaction
from backend.app.core.errors import ApiError

NOT_FOUND = "not_found"
FORBIDDEN = "readiness_forbidden"
UNAVAILABLE = "invitation_unavailable"
VALIDATION = "validation_error"

READINESS_SUBJECT = "readiness"
UNAVAILABLE_MESSAGE = "This invitation is no longer available."
FORBIDDEN_MESSAGE = "You do not have access to this assessment."


def _now() -> str:
    return utc_now().isoformat()


def _audit(
    connection: sqlite3.Connection,
    organization_id: str,
    actor_user_id: Optional[str],
    subject_id: str,
    action: str,
    outcome: str,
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
            READINESS_SUBJECT,
            subject_id,
            action,
            outcome,
            _now(),
        ),
    )


def _is_expired(row: sqlite3.Row) -> bool:
    if row["expires_at"] is None:
        return False
    try:
        return parse_isoformat(row["expires_at"]) <= utc_now()
    except ValueError:
        return True


def _resolve_invitation(
    connection: sqlite3.Connection, invitation_id: str, user_id: str
):
    """Resolve the caller's invitation or raise the safe shared outcome."""
    row = connection.execute(
        "SELECT * FROM candidate_invitations WHERE id = ?", (invitation_id,)
    ).fetchone()
    if row is None:
        raise ApiError(404, NOT_FOUND, "Invitation not found.")
    if row["candidate_user_id"] is not None and row["candidate_user_id"] != user_id:
        raise ApiError(403, FORBIDDEN, FORBIDDEN_MESSAGE)
    return row


def _closed_or_unavailable(
    connection: sqlite3.Connection, row: sqlite3.Row
) -> Optional[dict]:
    """Classify the probe: None when readable, else the closed card payload."""
    release = connection.execute(
        "SELECT status, ended_at FROM assessments"
        " WHERE organization_id = ? AND id = ?",
        (row["organization_id"], row["assessment_id"]),
    ).fetchone()
    if release is not None and release["status"] == "ended":
        return {"outcome": "closed", "closed_at": release["ended_at"]}
    unavailable = (
        row["status"] != "accepted"
        or row["candidate_user_id"] is None
        or _is_expired(row)
        or release is None
    )
    if unavailable:
        raise ApiError(410, UNAVAILABLE, UNAVAILABLE_MESSAGE)
    return None


def _assessment_summary(connection: sqlite3.Connection, row: sqlite3.Row) -> dict:
    """Title, duration, and question count from the pinned immutable release."""
    version = connection.execute(
        "SELECT content FROM assessment_versions"
        " WHERE organization_id = ? AND assessment_id = ? AND version_number = ?",
        (row["organization_id"], row["assessment_id"], row["release_version"]),
    ).fetchone()
    title = row["assessment_id"]
    duration_minutes: Optional[int] = None
    question_count = 0
    if version is not None:
        try:
            snapshot = json.loads(version["content"])
        except ValueError:
            snapshot = {}
        title = snapshot.get("title", title)
        raw_duration = snapshot.get("duration_minutes")
        duration_minutes = raw_duration if isinstance(raw_duration, int) else None
        questions = snapshot.get("questions")
        question_count = len(questions) if isinstance(questions, list) else 0
    return {
        "title": title,
        "duration_minutes": duration_minutes,
        "question_count": question_count,
    }


def _readiness_row(connection: sqlite3.Connection, row: sqlite3.Row):
    return connection.execute(
        "SELECT * FROM candidate_readiness"
        " WHERE organization_id = ? AND invitation_id = ?",
        (row["organization_id"], row["id"]),
    ).fetchone()


def _require_readiness(
    connection: sqlite3.Connection, invitation_id: str, user_id: str
):
    """Resolve a readable invitation for a mutation, creating its row once."""
    row = _resolve_invitation(connection, invitation_id, user_id)
    if _closed_or_unavailable(connection, row) is not None:
        raise ApiError(410, UNAVAILABLE, UNAVAILABLE_MESSAGE)
    now = _now()
    connection.execute(
        "INSERT OR IGNORE INTO candidate_readiness"
        " (organization_id, invitation_id, created_at, updated_at)"
        " VALUES (?, ?, ?, ?)",
        (row["organization_id"], row["id"], now, now),
    )
    return row


def _payload(connection: sqlite3.Connection, row: sqlite3.Row) -> dict:
    readiness = _readiness_row(connection, row)
    consent_state = readiness["consent_state"] if readiness else "not_given"
    device_state = readiness["device_check_state"] if readiness else "pending"
    practice_state = readiness["practice_state"] if readiness else "not_started"
    return {
        "outcome": "ready",
        "invitation_id": row["id"],
        "assessment_id": row["assessment_id"],
        "release_version": row["release_version"],
        **_assessment_summary(connection, row),
        "expires_at": row["expires_at"],
        "consent": {
            "state": consent_state,
            "revision": readiness["consent_revision"] if readiness else 0,
            "consented_at": readiness["consented_at"] if readiness else None,
        },
        "device_check": {
            "state": device_state,
            "checked_at": readiness["device_checked_at"] if readiness else None,
        },
        "practice": {
            "state": practice_state,
            "completed_at": (
                readiness["practice_completed_at"] if readiness else None
            ),
        },
        "start_authorized": consent_state == "given" and device_state == "passed",
        "start_authorized_at": (
            readiness["start_authorized_at"] if readiness else None
        ),
    }


def get_readiness_status(
    connection: sqlite3.Connection, invitation_id: str, user_id: str
) -> dict:
    """Probe the entry: ready summary, closed card, or one safe 410."""
    row = _resolve_invitation(connection, invitation_id, user_id)
    closed = _closed_or_unavailable(connection, row)
    if closed is not None:
        return closed
    return _payload(connection, row)


def record_consent(
    connection: sqlite3.Connection,
    invitation_id: str,
    user_id: str,
    revision: int,
) -> dict:
    """Persist consent against a revision; repeating it is a safe no-op."""
    if revision < 1:
        raise ApiError(422, VALIDATION, "Consent revision must be at least 1.")
    with transaction(connection) as active:
        row = _require_readiness(active, invitation_id, user_id)
        readiness = _readiness_row(active, row)
        if readiness["consent_state"] != "given" or revision > readiness[
            "consent_revision"
        ]:
            active.execute(
                "UPDATE candidate_readiness"
                " SET consent_state = 'given',"
                " consent_revision = MAX(consent_revision, ?),"
                " consented_at = ?, updated_at = ?"
                " WHERE organization_id = ? AND invitation_id = ?",
                (revision, _now(), _now(), row["organization_id"], row["id"]),
            )
            _audit(
                active, row["organization_id"], user_id, row["id"],
                "readiness.consent", "success",
            )
    return _payload(connection, row)


def record_device_check(
    connection: sqlite3.Connection,
    invitation_id: str,
    user_id: str,
    passed: bool,
) -> dict:
    """Store the latest device/environment check result and its time."""
    with transaction(connection) as active:
        row = _require_readiness(active, invitation_id, user_id)
        active.execute(
            "UPDATE candidate_readiness"
            " SET device_check_state = ?, device_checked_at = ?, updated_at = ?"
            " WHERE organization_id = ? AND invitation_id = ?",
            (
                "passed" if passed else "failed",
                _now(),
                _now(),
                row["organization_id"],
                row["id"],
            ),
        )
        _audit(
            active, row["organization_id"], user_id, row["id"],
            "readiness.device_check", "success" if passed else "failed",
        )
    return _payload(connection, row)


def complete_practice(
    connection: sqlite3.Connection, invitation_id: str, user_id: str
) -> dict:
    """Mark the non-scored practice sample completed; it never gates start."""
    with transaction(connection) as active:
        row = _require_readiness(active, invitation_id, user_id)
        active.execute(
            "UPDATE candidate_readiness"
            " SET practice_state = 'completed', practice_completed_at = ?,"
            " updated_at = ?"
            " WHERE organization_id = ? AND invitation_id = ?",
            (_now(), _now(), row["organization_id"], row["id"]),
        )
        _audit(
            active, row["organization_id"], user_id, row["id"],
            "readiness.practice", "success",
        )
    return _payload(connection, row)


def authorize_start(
    connection: sqlite3.Connection, invitation_id: str, user_id: str
) -> dict:
    """Authorize the Start action; never starts an attempt or a clock."""
    with transaction(connection) as active:
        row = _require_readiness(active, invitation_id, user_id)
        readiness = _readiness_row(active, row)
        authorized = (
            readiness["consent_state"] == "given"
            and readiness["device_check_state"] == "passed"
        )
        if authorized and readiness["start_authorized_at"] is None:
            active.execute(
                "UPDATE candidate_readiness"
                " SET start_authorized_at = ?, updated_at = ?"
                " WHERE organization_id = ? AND invitation_id = ?",
                (_now(), _now(), row["organization_id"], row["id"]),
            )
        _audit(
            active, row["organization_id"], user_id, row["id"],
            "readiness.start_authorization",
            "success" if authorized else "denied",
        )
    return {**_payload(connection, row), "handoff": "pending_cast_55"}
