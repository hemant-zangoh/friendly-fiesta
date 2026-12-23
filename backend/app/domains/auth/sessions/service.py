"""Opaque workspace session lifecycle owned by CAST-24."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from uuid import uuid4

from backend.app.core.auth import (
    SESSION_TTL,
    hash_token,
    isoformat,
    new_token,
    utc_now,
)
from backend.app.core.database import transaction


@dataclass(frozen=True)
class CreatedSession:
    token: str
    id: str
    expires_at: str


def create_session(
    connection: sqlite3.Connection,
    user_id: str,
) -> CreatedSession:
    now = utc_now()
    token = new_token()
    session_id = str(uuid4())
    expires_at = now + SESSION_TTL
    with transaction(connection):
        connection.execute(
            """
            INSERT INTO auth_sessions
                (id, user_id, token_hash, expires_at, revoked_at,
                 created_at, updated_at)
            VALUES (?, ?, ?, ?, NULL, ?, ?)
            """,
            (
                session_id,
                user_id,
                hash_token(token),
                isoformat(expires_at),
                isoformat(now),
                isoformat(now),
            ),
        )
    return CreatedSession(
        token=token,
        id=session_id,
        expires_at=isoformat(expires_at),
    )


def revoke_session(connection: sqlite3.Connection, session_id: str) -> None:
    now = isoformat(utc_now())
    with transaction(connection):
        connection.execute(
            """
            UPDATE auth_sessions
            SET revoked_at = ?, updated_at = ?
            WHERE id = ? AND revoked_at IS NULL
            """,
            (now, now, session_id),
        )


def revoke_all_user_sessions(
    connection: sqlite3.Connection,
    user_id: str,
) -> None:
    """Revoke active sessions as part of the caller's transaction."""
    now = isoformat(utc_now())
    connection.execute(
        """
        UPDATE auth_sessions
        SET revoked_at = ?, updated_at = ?
        WHERE user_id = ? AND revoked_at IS NULL
        """,
        (now, now, user_id),
    )
