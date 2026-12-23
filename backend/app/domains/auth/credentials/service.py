"""Account and password lifecycle owned by the auth domain (CAST-24)."""

from __future__ import annotations

import sqlite3
from datetime import timedelta
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHash, VerificationError, VerifyMismatchError

from backend.app.core.auth import (
    hash_token,
    isoformat,
    new_token,
    parse_isoformat,
    utc_now,
)
from backend.app.core.database import transaction
from backend.app.core.errors import ApiError
from backend.app.domains.auth.ports import MailDeliveryError, MailPort
from backend.app.domains.auth.schemas import RegisterRequest

VERIFICATION_TTL = timedelta(hours=24)
_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHash):
        return False


def _audit(
    connection: sqlite3.Connection,
    *,
    actor_user_id: str,
    action: str,
    outcome: str,
) -> None:
    connection.execute(
        """
        INSERT INTO auth_audit_events
            (id, actor_user_id, subject_type, subject_id, action, outcome,
             occurred_at)
        VALUES (?, ?, 'user', ?, ?, ?, ?)
        """,
        (
            str(uuid4()),
            actor_user_id,
            actor_user_id,
            action,
            outcome,
            isoformat(utc_now()),
        ),
    )


def register(
    connection: sqlite3.Connection,
    request: RegisterRequest,
    mail: MailPort,
) -> None:
    """Create a new unaffiliated account or return the same generic result."""
    now = utc_now()
    try:
        with transaction(connection):
            existing = connection.execute(
                "SELECT id FROM users WHERE email = ?",
                (request.email,),
            ).fetchone()
            if existing is not None:
                return
            user_id = str(uuid4())
            connection.execute(
                """
                INSERT INTO users
                    (id, email, display_name, status, created_at, updated_at)
                VALUES (?, ?, ?, 'active', ?, ?)
                """,
                (
                    user_id,
                    request.email,
                    request.display_name,
                    isoformat(now),
                    isoformat(now),
                ),
            )
            connection.execute(
                """
                INSERT INTO auth_credentials
                    (user_id, password_hash, email_verified, verified_at,
                     password_updated_at, created_at, updated_at)
                VALUES (?, ?, 0, NULL, ?, ?, ?)
                """,
                (
                    user_id,
                    hash_password(request.password),
                    isoformat(now),
                    isoformat(now),
                    isoformat(now),
                ),
            )
            token = new_token()
            connection.execute(
                """
                INSERT INTO auth_email_verifications
                    (id, user_id, token_hash, expires_at, consumed_at,
                     created_at)
                VALUES (?, ?, ?, ?, NULL, ?)
                """,
                (
                    str(uuid4()),
                    user_id,
                    hash_token(token),
                    isoformat(now + VERIFICATION_TTL),
                    isoformat(now),
                ),
            )
            try:
                mail.send_verification(request.email, token)
            except MailDeliveryError as exc:
                raise ApiError(
                    503,
                    "service_unavailable",
                    "Email delivery is not available.",
                ) from exc
            _audit(
                connection,
                actor_user_id=user_id,
                action="account.registered",
                outcome="accepted",
            )
    except ApiError:
        raise


def verify_email(connection: sqlite3.Connection, token: str) -> None:
    now = utc_now()
    with transaction(connection):
        row = connection.execute(
            """
            SELECT id, user_id, expires_at, consumed_at
            FROM auth_email_verifications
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
                "The verification link is invalid or expired.",
            )
        connection.execute(
            "UPDATE auth_email_verifications SET consumed_at = ? WHERE id = ?",
            (isoformat(now), row["id"]),
        )
        connection.execute(
            """
            UPDATE auth_credentials
            SET email_verified = 1, verified_at = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (isoformat(now), isoformat(now), row["user_id"]),
        )
        _audit(
            connection,
            actor_user_id=row["user_id"],
            action="account.email_verified",
            outcome="succeeded",
        )


def authenticate(
    connection: sqlite3.Connection,
    email: str,
    password: str,
) -> sqlite3.Row | None:
    row = connection.execute(
        """
        SELECT users.id, users.email, users.display_name,
               auth_credentials.password_hash,
               auth_credentials.email_verified
        FROM users
        JOIN auth_credentials ON auth_credentials.user_id = users.id
        WHERE users.email = ? AND users.status = 'active'
        """,
        (email,),
    ).fetchone()
    if row is None:
        return None
    if not verify_password(row["password_hash"], password):
        return None
    if not row["email_verified"]:
        return None
    return row


def set_password(
    connection: sqlite3.Connection,
    user_id: str,
    password: str,
) -> None:
    now = isoformat(utc_now())
    connection.execute(
        """
        UPDATE auth_credentials
        SET password_hash = ?, password_updated_at = ?, updated_at = ?
        WHERE user_id = ?
        """,
        (hash_password(password), now, now, user_id),
    )
