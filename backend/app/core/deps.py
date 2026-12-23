"""Request-scoped identity and authorization dependencies (CAST-24)."""

from __future__ import annotations

import sqlite3
from typing import Iterator, Optional

from fastapi import Depends, Request

from backend.app.core.auth import (
    AUTH_COOKIE_NAME,
    AuthContext,
    Membership,
    resolve_auth_context,
)
from backend.app.core.config import Settings
from backend.app.core.database import development_connection
from backend.app.core.errors import ApiError
from backend.app.domains.auth.ports import MailPort


def get_settings() -> Settings:
    return Settings.from_environ()


def get_connection() -> Iterator[sqlite3.Connection]:
    connection = development_connection()
    try:
        yield connection
    finally:
        connection.close()


def get_mail_port() -> MailPort:
    raise ApiError(
        503,
        "service_unavailable",
        "Email delivery is not configured.",
    )


def require_same_origin(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    expected = settings.auth_trusted_origin
    origin = request.headers.get("origin")
    if not expected or origin != expected:
        raise ApiError(403, "csrf_rejected", "Cross-state request was rejected.")


def get_auth_context(
    request: Request,
    connection: sqlite3.Connection = Depends(get_connection),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    token = request.cookies.get(AUTH_COOKIE_NAME)
    context = resolve_auth_context(connection, token, settings)
    if context is None:
        raise ApiError(401, "authentication_required", "Authentication is required.")
    return context


def current_principal(
    context: AuthContext = Depends(get_auth_context),
) -> AuthContext:
    return context


def require_membership(
    organization_id: str,
    required_role: Optional[str] = None,
):
    def dependency(
        context: AuthContext = Depends(current_principal),
    ) -> Membership:
        for membership in context.principal.memberships:
            if membership.organization_id != organization_id:
                continue
            if required_role is None or membership.role_name == required_role:
                return membership
        raise ApiError(
            403,
            "membership_required",
            "Workspace membership or role is required.",
        )

    return dependency
