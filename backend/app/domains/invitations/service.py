"""Candidate invitation issuance and lifecycle (CAST-29).

Owns recruiter-issued invitations bound to a tenant, a candidate email, and
an immutable release (assessment id plus the version pinned at issuance).
Invitation tokens are secrets: only their SHA-256 hash is stored, a token is
returned to the caller exactly once (creation or resend), and tokens never
appear in logs, payloads, or audit rows.

Expiry is evaluated lazily on read and accept because no background worker
exists; a revoked or expired invitation can never start or accept an
attempt. Delivery is recorded as intent only: no email provider is wired in
this slice, so every issuance-related action writes a delivery intent into
``audit_events`` and leaves ``delivery_state`` at ``pending``. Email receipt
requires provider evidence and is deliberately not claimed here.
"""

from __future__ import annotations

import re
import sqlite3
import uuid
from typing import List, Optional

from backend.app.core.auth import hash_token, isoformat, new_token, parse_isoformat, utc_now
from backend.app.core.database import transaction
from backend.app.core.errors import ApiError
from backend.app.core.pagination import (
    DEFAULT_PAGE_SIZE,
    clamp_limit,
    decode_cursor,
    encode_cursor,
)

NOT_FOUND = "not_found"
VALIDATION = "validation_error"
CONFLICT = "invitation_conflict"
RELEASE_CONFLICT = "release_conflict"
UNAVAILABLE = "invitation_unavailable"

INVITATION_SUBJECT = "invitation"
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
UNAVAILABLE_MESSAGE = "This invitation is no longer available."


def _now() -> str:
    return isoformat(utc_now())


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
            INVITATION_SUBJECT,
            subject_id,
            action,
            outcome,
            occurred_at,
        ),
    )


def _payload(row: sqlite3.Row) -> dict:
    """Safe representation; never carries the token hash or a token."""
    return {
        "id": row["id"],
        "organization_id": row["organization_id"],
        "assessment_id": row["assessment_id"],
        "release_version": row["release_version"],
        "candidate_email": row["candidate_email"],
        "candidate_user_id": row["candidate_user_id"],
        "group_label": row["group_label"],
        "status": row["status"],
        "delivery_state": row["delivery_state"],
        "expires_at": row["expires_at"],
        "last_reminded_at": row["last_reminded_at"],
        "accepted_at": row["accepted_at"],
        "revoked_at": row["revoked_at"],
        "token_rotations": row["token_rotations"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _require_invitation(
    connection: sqlite3.Connection, organization_id: str, invitation_id: str
):
    row = connection.execute(
        "SELECT * FROM candidate_invitations"
        " WHERE organization_id = ? AND id = ?",
        (organization_id, invitation_id),
    ).fetchone()
    if row is None:
        raise ApiError(404, NOT_FOUND, "Invitation not found.")
    return row


def _validate_candidate_email(email: str) -> str:
    normalized = email.strip().lower()
    if not normalized or len(normalized) > 254 or not EMAIL_PATTERN.match(normalized):
        raise ApiError(
            422,
            VALIDATION,
            "Candidate email must be a valid email address.",
        )
    return normalized


def _parse_expiry(raw: Optional[str]) -> Optional[str]:
    """Validate an optional expiry; naive, malformed, or past values are 422."""
    if raw is None:
        return None
    try:
        expiry = parse_isoformat(raw)
    except ValueError:
        raise ApiError(422, VALIDATION, "expires_at must be an ISO-8601 timestamp.")
    if expiry.tzinfo is None:
        raise ApiError(
            422,
            VALIDATION,
            "expires_at must include a timezone offset.",
        )
    if expiry <= utc_now():
        raise ApiError(
            422,
            VALIDATION,
            "expires_at must be in the future.",
        )
    return isoformat(expiry)


def _require_releasable_assessment(
    connection: sqlite3.Connection, organization_id: str, assessment_id: str
):
    """Resolve the immutable release target: tenant-owned and not ended."""
    row = connection.execute(
        "SELECT id, current_version, status FROM assessments"
        " WHERE organization_id = ? AND id = ?",
        (organization_id, assessment_id),
    ).fetchone()
    if row is None:
        raise ApiError(404, NOT_FOUND, "Assessment not found.")
    if row["status"] == "ended":
        raise ApiError(
            409,
            RELEASE_CONFLICT,
            "This assessment release has ended; it cannot be invited to.",
        )
    return row


def _insert_invitation(
    connection: sqlite3.Connection,
    organization_id: str,
    assessment: sqlite3.Row,
    candidate_email: str,
    group_label: str,
    expires_at: Optional[str],
    actor_user_id: Optional[str],
    now: str,
) -> tuple:
    """Insert one invitation and return (payload, plaintext token once)."""
    invitation_id = str(uuid.uuid4())
    token = new_token()
    connection.execute(
        "INSERT INTO candidate_invitations"
        " (organization_id, id, assessment_id, release_version,"
        " candidate_email, group_label, status, token_hash, delivery_state,"
        " expires_at, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?, 'invited', ?, 'pending', ?, ?, ?)",
        (
            organization_id,
            invitation_id,
            assessment["id"],
            assessment["current_version"],
            candidate_email,
            group_label,
            hash_token(token),
            expires_at,
            now,
            now,
        ),
    )
    _audit(
        connection,
        organization_id,
        actor_user_id,
        invitation_id,
        "invitation.issue",
        "success",
        now,
    )
    row = _require_invitation(connection, organization_id, invitation_id)
    return _payload(row), token


def create_invitation(
    connection: sqlite3.Connection,
    organization_id: str,
    assessment_id: str,
    candidate_email: str,
    actor_user_id: Optional[str],
    group_label: str = "",
    expires_at: Optional[str] = None,
) -> tuple:
    """Issue one invitation; duplicates for the same release and email 409."""
    email = _validate_candidate_email(candidate_email)
    parsed_expiry = _parse_expiry(expires_at)
    now = _now()
    with transaction(connection) as active:
        assessment = _require_releasable_assessment(active, organization_id, assessment_id)
        existing = active.execute(
            "SELECT 1 FROM candidate_invitations"
            " WHERE organization_id = ? AND assessment_id = ? AND candidate_email = ?",
            (organization_id, assessment["id"], email),
        ).fetchone()
        if existing is not None:
            raise ApiError(
                409,
                CONFLICT,
                "An invitation already exists for this candidate and assessment.",
            )
        return _insert_invitation(
            active,
            organization_id,
            assessment,
            email,
            group_label.strip()[:120],
            parsed_expiry,
            actor_user_id,
            now,
        )


def bulk_create_invitations(
    connection: sqlite3.Connection,
    organization_id: str,
    assessment_id: str,
    candidates: List[dict],
    actor_user_id: Optional[str],
    expires_at: Optional[str] = None,
) -> List[dict]:
    """Issue invitations per candidate with partial-success semantics.

    Each item resolves to ``created`` (with its one-time token), ``duplicate``
    (an invitation already exists for this release and email), or ``failed``
    with a reason. Replaying the same bulk request is therefore idempotent:
    previously created items come back as duplicates.
    """
    if not 1 <= len(candidates) <= 50:
        raise ApiError(422, VALIDATION, "Bulk invitations need between 1 and 50 candidates.")
    parsed_expiry = _parse_expiry(expires_at)
    now = _now()
    results: List[dict] = []
    with transaction(connection) as active:
        assessment = _require_releasable_assessment(active, organization_id, assessment_id)
        for candidate in candidates:
            raw_email = str(candidate.get("email", ""))
            group_label = str(candidate.get("group_label", "") or "")[:120]
            try:
                email = _validate_candidate_email(raw_email)
                existing = active.execute(
                    "SELECT 1 FROM candidate_invitations"
                    " WHERE organization_id = ? AND assessment_id = ? AND candidate_email = ?",
                    (organization_id, assessment["id"], email),
                ).fetchone()
                if existing is not None:
                    results.append(
                        {"candidate_email": email, "status": "duplicate", "reason": None}
                    )
                    continue
                payload, token = _insert_invitation(
                    active,
                    organization_id,
                    assessment,
                    email,
                    group_label,
                    parsed_expiry,
                    actor_user_id,
                    now,
                )
                results.append(
                    {
                        "candidate_email": email,
                        "status": "created",
                        "reason": None,
                        "invitation_id": payload["id"],
                        "token": token,
                    }
                )
            except ApiError as error:
                results.append(
                    {
                        "candidate_email": raw_email.strip().lower()[:254],
                        "status": "failed",
                        "reason": error.message,
                    }
                )
    return results


def resend_invitation(
    connection: sqlite3.Connection,
    organization_id: str,
    invitation_id: str,
    actor_user_id: Optional[str],
) -> tuple:
    """Rotate the invitation token; the previous token stops working."""
    row = _require_invitation(connection, organization_id, invitation_id)
    if row["status"] != "invited":
        raise ApiError(409, CONFLICT, "Only invited invitations can be resent.")
    now = _now()
    token = new_token()
    with transaction(connection) as active:
        active.execute(
            "UPDATE candidate_invitations"
            " SET token_hash = ?, token_rotations = token_rotations + 1,"
            " delivery_state = 'pending', updated_at = ?"
            " WHERE organization_id = ? AND id = ? AND status = 'invited'",
            (hash_token(token), now, organization_id, invitation_id),
        )
        _audit(
            active,
            organization_id,
            actor_user_id,
            invitation_id,
            "invitation.resend",
            "success",
            now,
        )
    return _payload(_require_invitation(connection, organization_id, invitation_id)), token


def remind_invitation(
    connection: sqlite3.Connection,
    organization_id: str,
    invitation_id: str,
    actor_user_id: Optional[str],
) -> dict:
    """Record a reminder delivery intent without rotating the token."""
    row = _require_invitation(connection, organization_id, invitation_id)
    if row["status"] != "invited":
        raise ApiError(409, CONFLICT, "Only invited invitations can be reminded.")
    now = _now()
    with transaction(connection) as active:
        active.execute(
            "UPDATE candidate_invitations"
            " SET last_reminded_at = ?, delivery_state = 'pending', updated_at = ?"
            " WHERE organization_id = ? AND id = ? AND status = 'invited'",
            (now, now, organization_id, invitation_id),
        )
        _audit(
            active,
            organization_id,
            actor_user_id,
            invitation_id,
            "invitation.remind",
            "success",
            now,
        )
    return _payload(_require_invitation(connection, organization_id, invitation_id))


def revoke_invitation(
    connection: sqlite3.Connection,
    organization_id: str,
    invitation_id: str,
    actor_user_id: Optional[str],
) -> dict:
    """Revoke an invitation so it can no longer be accepted."""
    row = _require_invitation(connection, organization_id, invitation_id)
    if row["status"] == "revoked":
        raise ApiError(409, CONFLICT, "This invitation is already revoked.")
    if row["status"] == "accepted":
        raise ApiError(409, CONFLICT, "This invitation has already been accepted.")
    now = _now()
    with transaction(connection) as active:
        active.execute(
            "UPDATE candidate_invitations"
            " SET status = 'revoked', revoked_at = ?, updated_at = ?"
            " WHERE organization_id = ? AND id = ?",
            (now, now, organization_id, invitation_id),
        )
        _audit(
            active,
            organization_id,
            actor_user_id,
            invitation_id,
            "invitation.revoke",
            "success",
            now,
        )
    return _payload(_require_invitation(connection, organization_id, invitation_id))


def _is_expired(row: sqlite3.Row) -> bool:
    if row["expires_at"] is None:
        return False
    try:
        return parse_isoformat(row["expires_at"]) <= utc_now()
    except ValueError:
        return True


def accept_invitation(
    connection: sqlite3.Connection,
    organization_id: str,
    token: str,
    candidate_email: str,
    candidate_user_id: str,
) -> dict:
    """Accept by token; every failure path returns one safe unavailable result.

    Unknown tokens, invitations from another workspace, revoked or expired
    invitations, ended releases, and emails that do not match the verified
    account all produce the same generic 410 so unrelated account data is
    never revealed.
    """
    row = connection.execute(
        "SELECT * FROM candidate_invitations WHERE token_hash = ?",
        (hash_token(token),),
    ).fetchone()
    generic_unavailable = ApiError(410, UNAVAILABLE, UNAVAILABLE_MESSAGE)
    if row is None or row["organization_id"] != organization_id:
        raise generic_unavailable
    if row["status"] != "invited" or _is_expired(row):
        raise generic_unavailable
    release = connection.execute(
        "SELECT status FROM assessments"
        " WHERE organization_id = ? AND id = ?",
        (organization_id, row["assessment_id"]),
    ).fetchone()
    if release is None or release["status"] == "ended":
        raise generic_unavailable
    if row["candidate_email"].lower() != candidate_email.strip().lower():
        raise generic_unavailable

    now = _now()
    with transaction(connection) as active:
        active.execute(
            "UPDATE candidate_invitations"
            " SET status = 'accepted', candidate_user_id = ?, accepted_at = ?,"
            " updated_at = ?"
            " WHERE organization_id = ? AND id = ? AND status = 'invited'",
            (candidate_user_id, now, now, organization_id, row["id"]),
        )
        _audit(
            active,
            organization_id,
            None,
            row["id"],
            "invitation.accept",
            "success",
            now,
        )
    return _payload(_require_invitation(connection, organization_id, row["id"]))


def list_invitations(
    connection: sqlite3.Connection,
    organization_id: str,
    assessment_id: Optional[str] = None,
    limit: int = DEFAULT_PAGE_SIZE,
    cursor: Optional[str] = None,
) -> dict:
    """Bounded list of the workspace's invitations, newest-first by id."""
    page_size = clamp_limit(limit)
    query = "SELECT id FROM candidate_invitations WHERE organization_id = ?"
    params: List[object] = [organization_id]
    if assessment_id is not None:
        query += " AND assessment_id = ?"
        params.append(assessment_id)
    query += " ORDER BY id"
    row_ids = [
        row["id"] for row in connection.execute(query, tuple(params)).fetchall()
    ]
    if cursor is not None:
        after = decode_cursor(cursor)
        row_ids = [row_id for row_id in row_ids if row_id > after]
    page_ids = row_ids[:page_size]
    next_cursor = encode_cursor(page_ids[-1]) if len(row_ids) > page_size else None
    items = [
        _payload(_require_invitation(connection, organization_id, row_id))
        for row_id in page_ids
    ]
    return {"items": items, "limit": page_size, "next_cursor": next_cursor}
