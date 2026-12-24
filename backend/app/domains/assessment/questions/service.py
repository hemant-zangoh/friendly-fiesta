"""Candidate question navigation and versioned answer drafts (CAST-26).

Owns the pinned released question set for one started attempt session,
ordered navigation, and optimistic per-question draft writes. The question
set is pinned to the session's immutable released version; every draft
carries a per-question ``revision`` and stale writes are rejected with 409
so an older response can never overwrite newer work. Attempt handoff,
timing-policy enforcement, and submission land with CAST-55; this service
never submits an attempt.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import timedelta
from typing import Optional

from backend.app.core.auth import isoformat, parse_isoformat, utc_now
from backend.app.core.database import transaction
from backend.app.core.errors import ApiError

NOT_FOUND = "not_found"
FORBIDDEN = "session_forbidden"
SUBMITTED = "session_submitted"
VALIDATION = "validation_error"
STALE_REVISION = "stale_question_draft_revision"
RELEASE_UNAVAILABLE = "release_unavailable"

MAX_ANSWER_LENGTH = 10000
CHOICE_QUESTION_TYPE = "multiple_choice"
FORBIDDEN_MESSAGE = "You do not have access to this assessment."
STALE_MESSAGE = "The answer changed since it was loaded. Reload and retry."


def _now() -> str:
    return isoformat(utc_now())


def _resolve_session(
    connection: sqlite3.Connection, session_id: str, user_id: str
):
    """Resolve the caller's session or raise the safe shared outcome."""
    row = connection.execute(
        "SELECT * FROM sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if row is None:
        raise ApiError(404, NOT_FOUND, "Session not found.")
    if row["candidate_user_id"] != user_id:
        raise ApiError(403, FORBIDDEN, FORBIDDEN_MESSAGE)
    return row


def _pinned_questions(connection: sqlite3.Connection, session_row):
    """Return the version row, parsed snapshot, and ordered question list."""
    version = connection.execute(
        "SELECT * FROM assessment_versions"
        " WHERE organization_id = ? AND id = ?",
        (session_row["organization_id"], session_row["assessment_version_id"]),
    ).fetchone()
    if version is None:
        raise ApiError(
            409, RELEASE_UNAVAILABLE, "The released assessment is unavailable."
        )
    try:
        snapshot = json.loads(version["content"])
    except ValueError:
        raise ApiError(
            409, RELEASE_UNAVAILABLE, "The released assessment is unavailable."
        )
    questions = snapshot.get("questions")
    if not isinstance(questions, list):
        questions = []
    return version, snapshot, questions


def _answer_kind(question_type: str) -> str:
    return "choice" if question_type == CHOICE_QUESTION_TYPE else "written"


def _released_choices(question: dict) -> Optional[list]:
    """Return validated released options, or None when the contract has none."""
    choices = question.get("choices")
    if not isinstance(choices, list):
        return None
    payload = []
    for choice in choices:
        if (
            isinstance(choice, dict)
            and isinstance(choice.get("id"), str)
            and isinstance(choice.get("label"), str)
        ):
            payload.append({"id": choice["id"], "label": choice["label"]})
    return payload or None


def _draft_payload(row: Optional[sqlite3.Row]) -> Optional[dict]:
    if row is None:
        return None
    return {
        "kind": row["answer_kind"],
        "text": row["answer_text"],
        "choice_id": row["choice_id"],
        "revision": row["revision"],
        "updated_at": row["updated_at"],
    }


def _question_payload(question: dict, draft_row: Optional[sqlite3.Row]) -> dict:
    return {
        "id": str(question.get("id") or ""),
        "position": int(question.get("position") or 0),
        "question_type": str(question.get("question_type") or ""),
        "prompt": str(question.get("prompt") or ""),
        "points_max": int(question.get("points_max") or 0),
        "requirements": str(question.get("requirements") or ""),
        "answer_kind": _answer_kind(str(question.get("question_type") or "")),
        "choices": _released_choices(question),
        "draft": _draft_payload(draft_row),
    }


def _drafts_by_question(
    connection: sqlite3.Connection, organization_id: str, session_id: str
):
    rows = connection.execute(
        "SELECT * FROM question_answer_drafts"
        " WHERE organization_id = ? AND session_id = ?",
        (organization_id, session_id),
    ).fetchall()
    return {row["question_id"]: row for row in rows}


def get_questions(
    connection: sqlite3.Connection, session_id: str, user_id: str
) -> dict:
    """Read the pinned question set with drafts, progress, and server time."""
    session_row = _resolve_session(connection, session_id, user_id)
    version, snapshot, questions = _pinned_questions(connection, session_row)
    drafts = _drafts_by_question(
        connection, session_row["organization_id"], session_row["id"]
    )
    duration = snapshot.get("duration_minutes")
    duration_minutes = duration if isinstance(duration, int) else None
    deadline = None
    if duration_minutes is not None and session_row["started_at"] is not None:
        try:
            deadline = isoformat(
                parse_isoformat(session_row["started_at"])
                + timedelta(minutes=duration_minutes)
            )
        except ValueError:
            deadline = None
    question_payloads = [
        _question_payload(question, drafts.get(question.get("id")))
        for question in questions
    ]
    answered = sum(
        1 for payload in question_payloads if payload["draft"] is not None
    )
    return {
        "session_id": session_row["id"],
        "assessment_id": version["assessment_id"],
        "title": str(snapshot.get("title") or ""),
        "description": str(snapshot.get("description") or ""),
        "duration_minutes": duration_minutes,
        "server_time": _now(),
        "deadline": deadline,
        "submitted": session_row["submitted_at"] is not None,
        "progress": {"answered": answered, "total": len(question_payloads)},
        "questions": question_payloads,
    }


def update_answer(
    connection: sqlite3.Connection,
    session_id: str,
    question_id: str,
    user_id: str,
    revision: int,
    kind: str,
    text: Optional[str],
    choice_id: Optional[str],
) -> dict:
    """Save one answer draft against its optimistic per-question revision."""
    session_row = _resolve_session(connection, session_id, user_id)
    if session_row["submitted_at"] is not None:
        raise ApiError(409, SUBMITTED, "This assessment session is submitted.")
    _, _, questions = _pinned_questions(connection, session_row)
    question = next(
        (item for item in questions if item.get("id") == question_id), None
    )
    if question is None:
        raise ApiError(404, NOT_FOUND, "Question not found in this assessment.")
    expected_kind = _answer_kind(str(question.get("question_type") or ""))
    if kind != expected_kind:
        raise ApiError(
            422, VALIDATION, "The answer kind does not match the question type."
        )
    if kind == "written":
        if text is None:
            raise ApiError(422, VALIDATION, "A written answer is required.")
        if len(text) > MAX_ANSWER_LENGTH:
            raise ApiError(
                422,
                VALIDATION,
                f"Answers must be {MAX_ANSWER_LENGTH} characters or fewer.",
            )
        stored_text, stored_choice = text, None
    else:
        choices = _released_choices(question)
        if not choices:
            raise ApiError(
                422,
                VALIDATION,
                "The options for this question are unavailable.",
            )
        if choice_id not in {choice["id"] for choice in choices}:
            raise ApiError(
                422, VALIDATION, "Choose one of the listed options."
            )
        stored_text, stored_choice = None, choice_id
    organization_id = session_row["organization_id"]
    now = _now()
    with transaction(connection) as active:
        row = active.execute(
            "SELECT * FROM question_answer_drafts"
            " WHERE organization_id = ? AND session_id = ? AND question_id = ?",
            (organization_id, session_id, question_id),
        ).fetchone()
        if row is None:
            if revision != 0:
                raise ApiError(409, STALE_REVISION, STALE_MESSAGE)
            active.execute(
                "INSERT INTO question_answer_drafts"
                " (organization_id, id, session_id, question_id, answer_kind,"
                " answer_text, choice_id, revision, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
                (
                    organization_id,
                    str(uuid.uuid4()),
                    session_id,
                    question_id,
                    kind,
                    stored_text,
                    stored_choice,
                    now,
                    now,
                ),
            )
            new_revision = 1
        elif row["revision"] != revision:
            raise ApiError(409, STALE_REVISION, STALE_MESSAGE)
        elif (
            row["answer_kind"] == kind
            and row["answer_text"] == stored_text
            and row["choice_id"] == stored_choice
        ):
            new_revision = row["revision"]
        else:
            active.execute(
                "UPDATE question_answer_drafts SET answer_kind = ?,"
                " answer_text = ?, choice_id = ?, revision = revision + 1,"
                " updated_at = ?"
                " WHERE organization_id = ? AND session_id = ? AND question_id = ?",
                (
                    kind,
                    stored_text,
                    stored_choice,
                    now,
                    organization_id,
                    session_id,
                    question_id,
                ),
            )
            new_revision = row["revision"] + 1
    return {
        "question_id": question_id,
        "draft": {
            "kind": kind,
            "text": stored_text,
            "choice_id": stored_choice,
            "revision": new_revision,
            "updated_at": now,
        },
    }
