"""Authenticated principal resolution for Interview OS (CAST-24)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from json import loads
from secrets import token_urlsafe
import sqlite3
from typing import Optional

from backend.app.core.config import Settings
from backend.app.core.errors import ApiError

AUTH_COOKIE_NAME = "cast_session"
FIXTURE_TOKEN_PREFIX = "fixture:"
SESSION_TTL = timedelta(hours=8)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def isoformat(value: datetime) -> str:
    return value.isoformat()


def parse_isoformat(value: str) -> datetime:
    return datetime.fromisoformat(value)


def new_token() -> str:
    return token_urlsafe(32)


def hash_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Membership:
    organization_id: str
    organization_name: str
    role_id: str
    role_name: str
    permissions: tuple[str, ...]


@dataclass(frozen=True)
class AuthSession:
    id: str
    user_id: str
    expires_at: str


@dataclass(frozen=True)
class AuthPrincipal:
    id: str
    email: str
    display_name: str
    email_verified: bool
    memberships: tuple[Membership, ...]


@dataclass(frozen=True)
class AuthContext:
    principal: AuthPrincipal
    session: AuthSession


def _memberships(connection: sqlite3.Connection, user_id: str) -> tuple[Membership, ...]:
    rows = connection.execute(
        """
        SELECT
            memberships.organization_id,
            organizations.name AS organization_name,
            roles.id AS role_id,
            roles.name AS role_name,
            roles.permissions
        FROM memberships
        JOIN organizations
            ON organizations.id = memberships.organization_id
        JOIN roles
            ON roles.organization_id = memberships.organization_id
           AND roles.id = memberships.role_id
        WHERE memberships.user_id = ?
          AND memberships.status = 'active'
          AND organizations.status = 'active'
        ORDER BY organizations.id, roles.id
        """,
        (user_id,),
    ).fetchall()
    return tuple(
        Membership(
            organization_id=row["organization_id"],
            organization_name=row["organization_name"],
            role_id=row["role_id"],
            role_name=row["role_name"],
            permissions=tuple(loads(row["permissions"])),
        )
        for row in rows
    )


def _principal(
    connection: sqlite3.Connection,
    user: sqlite3.Row,
    session: AuthSession,
) -> AuthContext:
    return AuthContext(
        principal=AuthPrincipal(
            id=user["id"],
            email=user["email"],
            display_name=user["display_name"],
            email_verified=bool(user["email_verified"]),
            memberships=_memberships(connection, user["id"]),
        ),
        session=session,
    )


def resolve_auth_context(
    connection: sqlite3.Connection,
    token: Optional[str],
    settings: Settings,
) -> Optional[AuthContext]:
    """Resolve an opaque session, rejecting fixture identities in production."""
    if not token:
        return None
    if token.startswith(FIXTURE_TOKEN_PREFIX):
        if not settings.auth_allow_fixture_identity:
            raise ApiError(
                403,
                "development_identity_disabled",
                "Development identity is not available.",
            )
        user_id = token[len(FIXTURE_TOKEN_PREFIX):]
        user = connection.execute(
            """
            SELECT users.id, users.email, users.display_name,
                   auth_credentials.email_verified
            FROM users
            JOIN auth_credentials ON auth_credentials.user_id = users.id
            WHERE users.id = ? AND users.status = 'active'
            """,
            (user_id,),
        ).fetchone()
        if user is None:
            return None
        session = AuthSession(
            id=token,
            user_id=user["id"],
            expires_at=isoformat(utc_now() + SESSION_TTL),
        )
        return _principal(connection, user, session)

    session_row = connection.execute(
        """
        SELECT id, user_id, expires_at, revoked_at
        FROM auth_sessions
        WHERE token_hash = ?
        """,
        (hash_token(token),),
    ).fetchone()
    if session_row is None or session_row["revoked_at"] is not None:
        return None
    if parse_isoformat(session_row["expires_at"]) <= utc_now():
        return None
    user = connection.execute(
        """
        SELECT users.id, users.email, users.display_name,
               auth_credentials.email_verified
        FROM users
        JOIN auth_credentials ON auth_credentials.user_id = users.id
        WHERE users.id = ? AND users.status = 'active'
        """,
        (session_row["user_id"],),
    ).fetchone()
    if user is None:
        return None
    session = AuthSession(
        id=session_row["id"],
        user_id=session_row["user_id"],
        expires_at=session_row["expires_at"],
    )
    return _principal(connection, user, session)
