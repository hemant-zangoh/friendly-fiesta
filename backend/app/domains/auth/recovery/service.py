"""Single-use password recovery flow owned by CAST-24."""

from __future__ import annotations

import sqlite3
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

from backend.app.core.auth import (
    hash_token,
    isoformat,
    new_token,
    parse_isoformat,
    utc_now,
)
from backend.app.core.database import transaction
from backend.app.core.errors import ApiError
from backend.app.domains.auth.credentials.service import set_password
from backend.app.domains.auth.ports import MailDeliveryError, MailPort
from backend.app.domains.auth.sessions.service import revoke_all_user_sessions

RECOVERY_TTL = timedelta(minutes=30)
THROTTLE_WINDOW = timedelta(minutes=15)
THROTTLE_LIMIT = 5


def _subject_hash(email: str) -> str:
    return sha256(email.encode("utf-8")).hexdigest()


def _throttled(connection: sqlite3.Connection, email: str) -> bool:
    now = utc_now()
    cutoff = isoformat(now - THROTTLE_WINDOW)
    subject = _subject_hash(email)
    count = connection.execute(
        """
        SELECT COUNT(*) AS n
        FROM auth_throttle_events
        WHERE purpose = 'password_recovery'
          AND subject_hash = ?
          AND occurred_at >= ?
        """,
        (subject, cutoff),
    ).fetchone()["n"]
    if count >= THROTTLE_LIMIT:
        return True
    with transaction(connection):
        connection.execute(
            """
            INSERT INTO auth_throttle_events
                (id, purpose, subject_hash, occurred_at)
            VALUES (?, 'password_recovery', ?, ?)
            """,
            (str(uuid4()), subject, isoformat(now)),
        )
    return False


def request_recovery(
    connection: sqlite3.Connection,
    email: str,
    mail: MailPort,
) -> None:
    """Create and deliver a recovery token without revealing account state."""
    if _throttled(connection, email):
        return
    user = connection.execute(
        """
        SELECT users.id
        FROM users
        JOIN auth_credentials ON auth_credentials.user_id = users.id
        WHERE users.email = ? AND users.status = 'active'
        """,
        (email,),
    ).fetchone()
    if user is None:
        return
    now = utc_now()
    token = new_token()
    try:
        with transaction(connection):
            connection.execute(
                """
                INSERT INTO auth_password_resets
                    (id, user_id, token_hash, expires_at, consumed_at,
                     created_at)
                VALUES (?, ?, ?, ?, NULL, ?)
                """,
                (
                    str(uuid4()),
                    user["id"],
                    hash_token(token),
                    isoformat(now + RECOVERY_TTL),
                    isoformat(now),
                ),
            )
            try:
                mail.send_password_recovery(email, token)
            except MailDeliveryError as exc:
                raise ApiError(
                    503,
                    "service_unavailable",
                    "Email delivery is not available.",
                ) from exc
    except ApiError:
        raise


def reset_password(
    connection: sqlite3.Connection,
    token: str,
    password: str,
) -> None:
    now = utc_now()
    with transaction(connection):
        row = connection.execute(
            """
            SELECT id, user_id, expires_at, consumed_at
            FROM auth_password_resets
            WHERE token_hash = ?
            """,
            (hash_token(token),),
        ).fetchone()
        if (
            row is None
            or row["consumed_at"] is not None
            or parse_isoformat(row["expires_at"]) <= now
        ):
            raise ApiError(
                400,
                "authentication_failed",
                "The recovery link is invalid or expired.",
            )
        set_password(connection, row["user_id"], password)
        connection.execute(
            "UPDATE auth_password_resets SET consumed_at = ? WHERE id = ?",
            (isoformat(now), row["id"]),
        )
        revoke_all_user_sessions(connection, row["user_id"])
        connection.execute(
            """
            INSERT INTO auth_audit_events
                (id, actor_user_id, subject_type, subject_id, action, outcome,
                 occurred_at)
            VALUES (?, ?, 'user', ?, 'account.password_reset', 'succeeded', ?)
            """,
            (str(uuid4()), row["user_id"], row["user_id"], isoformat(now)),
        )
