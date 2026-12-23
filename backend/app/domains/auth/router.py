"""Workspace authentication endpoints (CAST-24)."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Request, Response

from backend.app.core.auth import (
    AUTH_COOKIE_NAME,
    SESSION_TTL,
    AuthContext,
    resolve_auth_context,
)
from backend.app.core.config import Settings
from backend.app.core.deps import (
    current_principal,
    get_connection,
    get_mail_port,
    get_settings,
    require_same_origin,
)
from backend.app.core.errors import ApiError
from backend.app.domains.auth.credentials.service import (
    authenticate,
    register as register_account,
    verify_email,
)
from backend.app.domains.auth.ports import MailPort
from backend.app.domains.auth.recovery.service import (
    request_recovery,
    reset_password,
)
from backend.app.domains.auth.schemas import (
    AuthAcceptedResponse,
    AuthStateResponse,
    ForgotPasswordRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SignInRequest,
    VerifyRequest,
)
from backend.app.domains.auth.sessions.service import (
    create_session,
    revoke_session,
)

router = APIRouter(prefix="/auth", tags=["auth"])
GENERIC_ACCEPTED = "If the account exists, instructions were sent."


def _set_session_cookie(
    response: Response,
    token: str,
    settings: Settings,
) -> None:
    response.set_cookie(
        AUTH_COOKIE_NAME,
        token,
        max_age=int(SESSION_TTL.total_seconds()),
        path="/api",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )


def _auth_state(context: AuthContext) -> AuthStateResponse:
    principal = context.principal
    return AuthStateResponse(
        user={
            "id": principal.id,
            "email": principal.email,
            "display_name": principal.display_name,
            "email_verified": principal.email_verified,
        },
        memberships=[
            {
                "organization_id": membership.organization_id,
                "organization_name": membership.organization_name,
                "role_id": membership.role_id,
                "role_name": membership.role_name,
                "permissions": list(membership.permissions),
            }
            for membership in principal.memberships
        ],
        session={
            "id": context.session.id,
            "expires_at": context.session.expires_at,
        },
    )


@router.post(
    "/register",
    status_code=202,
    response_model=AuthAcceptedResponse,
    summary="Register an unaffiliated workspace account",
)
def register(
    body: RegisterRequest,
    response: Response,
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
    mail: MailPort = Depends(get_mail_port),
    settings: Settings = Depends(get_settings),
) -> AuthAcceptedResponse:
    del response, settings
    register_account(connection, body, mail)
    return AuthAcceptedResponse(message=GENERIC_ACCEPTED)


@router.post(
    "/verify",
    status_code=202,
    response_model=AuthAcceptedResponse,
    summary="Verify an account email address",
)
def verify(
    body: VerifyRequest,
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> AuthAcceptedResponse:
    verify_email(connection, body.token)
    return AuthAcceptedResponse(message=GENERIC_ACCEPTED)


@router.post(
    "/sign-in",
    response_model=AuthStateResponse,
    summary="Sign in and rotate the browser session",
)
def sign_in(
    body: SignInRequest,
    response: Response,
    request: Request,
    connection: sqlite3.Connection = Depends(get_connection),
    settings: Settings = Depends(get_settings),
    _origin: None = Depends(require_same_origin),
) -> AuthStateResponse:
    user = authenticate(connection, body.email, body.password)
    if user is None:
        raise ApiError(
            401,
            "authentication_failed",
            "Email or password is incorrect.",
        )
    previous_token = request.cookies.get(AUTH_COOKIE_NAME)
    previous = resolve_auth_context(connection, previous_token, settings)
    if previous is not None:
        revoke_session(connection, previous.session.id)
    created = create_session(connection, user["id"])
    _set_session_cookie(response, created.token, settings)
    context = resolve_auth_context(connection, created.token, settings)
    if context is None:
        raise ApiError(500, "internal_error", "Session could not be created.")
    return _auth_state(context)


@router.post(
    "/sign-out",
    status_code=204,
    summary="Revoke the current session",
)
def sign_out(
    response: Response,
    context: AuthContext = Depends(current_principal),
    connection: sqlite3.Connection = Depends(get_connection),
    settings: Settings = Depends(get_settings),
    _origin: None = Depends(require_same_origin),
) -> Response:
    del settings
    revoke_session(connection, context.session.id)
    response.delete_cookie(AUTH_COOKIE_NAME, path="/api")
    return response


@router.get(
    "/me",
    response_model=AuthStateResponse,
    summary="Return the authenticated principal and server-derived memberships",
)
def me(
    context: AuthContext = Depends(current_principal),
) -> AuthStateResponse:
    return _auth_state(context)


@router.post(
    "/forgot-password",
    status_code=202,
    response_model=AuthAcceptedResponse,
    summary="Request a single-use password recovery message",
)
def forgot_password(
    body: ForgotPasswordRequest,
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
    mail: MailPort = Depends(get_mail_port),
) -> AuthAcceptedResponse:
    request_recovery(connection, body.email, mail)
    return AuthAcceptedResponse(message=GENERIC_ACCEPTED)


@router.post(
    "/reset-password",
    response_model=AuthAcceptedResponse,
    summary="Use a recovery token and revoke all account sessions",
)
def reset(
    body: ResetPasswordRequest,
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
) -> AuthAcceptedResponse:
    reset_password(connection, body.token, body.password)
    return AuthAcceptedResponse(message="Password updated.")
