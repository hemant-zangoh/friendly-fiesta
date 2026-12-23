"""Focused authentication and recovery checks for CAST-24."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.core.auth import (
    AUTH_COOKIE_NAME,
    SESSION_TTL,
    hash_token,
    isoformat,
    resolve_auth_context,
    utc_now,
)
from backend.app.core.config import Settings
from backend.app.core.database import (
    apply_sql_file,
    development_connection,
    migrate_down,
    migrate_up,
    transaction,
)
from backend.app.core.deps import get_mail_port, require_membership
from backend.app.core.errors import ApiError
from backend.app.domains.auth.sessions.service import create_session
from backend.app.main import app

ORIGIN = "http://testserver"
ORIGIN_HEADERS = {"Origin": ORIGIN}
PASSWORD = "correct-horse-battery"


class CaptureMail:
    def __init__(self):
        self.verifications = []
        self.recoveries = []

    def send_verification(self, email, token):
        self.verifications.append((email, token))

    def send_password_recovery(self, email, token):
        self.recoveries.append((email, token))


@pytest.fixture()
def environment(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "auth.db"))
    monkeypatch.setenv("AUTH_TRUSTED_ORIGIN", ORIGIN)
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "false")
    monkeypatch.setenv("AUTH_ALLOW_FIXTURE_IDENTITY", "false")
    connection = development_connection()
    migrate_up(connection)
    connection.close()


@pytest.fixture()
def client(environment):
    mail = CaptureMail()
    app.dependency_overrides[get_mail_port] = lambda: mail
    with TestClient(app) as test_client:
        yield test_client, mail
    app.dependency_overrides.clear()


def connection():
    return development_connection()


def post(client, path, body=None, headers=ORIGIN_HEADERS):
    return client.post(f"/api/v1/auth/{path}", json=body, headers=headers)


def register_and_verify(client, email="recruiter@example.com"):
    response = post(
        client,
        "register",
        {
            "email": email,
            "display_name": "Recruiter",
            "password": PASSWORD,
        },
    )
    assert response.status_code == 202
    mail = app.dependency_overrides[get_mail_port]()
    verification_token = mail.verifications[-1][1]
    assert post(client, "verify", {"token": verification_token}).status_code == 202
    return verification_token


def sign_in(client, email="recruiter@example.com", password=PASSWORD):
    response = post(
        client,
        "sign-in",
        {"email": email, "password": password},
    )
    assert response.status_code == 200
    return response


def seed_workspace(database, user_id, suffix):
    organization_id = f"org-{suffix}"
    role_id = f"role-{suffix}"
    with transaction(database):
        database.execute(
            """
            INSERT INTO organizations
                (id, name, slug, status, created_at, updated_at)
            VALUES (?, ?, ?, 'active', ?, ?)
            """,
            (
                organization_id,
                f"Organization {suffix}",
                f"{organization_id}-slug",
                isoformat(utc_now()),
                isoformat(utc_now()),
            ),
        )
        database.execute(
            """
            INSERT INTO roles
                (organization_id, id, name, permissions, created_at, updated_at)
            VALUES (?, ?, 'candidate', '["assessment.read"]', ?, ?)
            """,
            (
                organization_id,
                role_id,
                isoformat(utc_now()),
                isoformat(utc_now()),
            ),
        )
        database.execute(
            """
            INSERT INTO memberships
                (organization_id, id, user_id, role_id, status,
                 created_at, updated_at)
            VALUES (?, ?, ?, ?, 'active', ?, ?)
            """,
            (
                organization_id,
                f"member-{suffix}",
                user_id,
                role_id,
                isoformat(utc_now()),
                isoformat(utc_now()),
            ),
        )
    return organization_id


def auth_cookie_token(client):
    return client.cookies.get(AUTH_COOKIE_NAME)


def test_registration_is_unaffiliated_and_duplicate_safe(client):
    test_client, mail = client
    first = post(
        test_client,
        "register",
        {
            "email": "person@example.com",
            "display_name": "Person",
            "password": PASSWORD,
        },
    )
    second = post(
        test_client,
        "register",
        {
            "email": "person@example.com",
            "display_name": "Person",
            "password": PASSWORD,
        },
    )

    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()
    assert mail.verifications == [("person@example.com", mail.verifications[0][1])]
    database = connection()
    try:
        users = database.execute("SELECT COUNT(*) AS n FROM users").fetchone()
        credentials = database.execute(
            "SELECT COUNT(*) AS n FROM auth_credentials"
        ).fetchone()
        memberships = database.execute(
            "SELECT COUNT(*) AS n FROM memberships"
        ).fetchone()
        assert users["n"] == credentials["n"] == 1
        assert memberships["n"] == 0
    finally:
        database.close()
    assert mail.verifications[0][1] not in first.text


def test_registration_rejects_organization_and_role_fields(client):
    test_client, _ = client
    response = post(
        test_client,
        "register",
        {
            "email": "person@example.com",
            "display_name": "Person",
            "password": PASSWORD,
            "organization_id": "org-alpha",
            "role_id": "role-recruiter",
        },
    )

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_membership_is_server_derived_and_tenant_scoped(client):
    test_client, _ = client
    register_and_verify(test_client)
    sign_in(test_client)
    database = connection()
    try:
        user = database.execute("SELECT id FROM users").fetchone()
        org_a = seed_workspace(database, user["id"], "alpha")
        database.execute(
            """
            INSERT INTO users (id, email, display_name, created_at, updated_at)
            VALUES ('user-beta', 'beta@example.com', 'Beta', ?, ?)
            """,
            (isoformat(utc_now()), isoformat(utc_now())),
        )
        database.commit()
        seed_workspace(database, "user-beta", "beta")
        context = resolve_auth_context(
            database,
            auth_cookie_token(test_client),
            Settings.from_environ(),
        )
        assert context is not None
        membership = require_membership(org_a, "candidate")(context)
        assert membership.organization_id == org_a
        with pytest.raises(ApiError) as raised:
            require_membership("org-beta", "candidate")(context)
        assert raised.value.status_code == 403
        with pytest.raises(ApiError):
            require_membership(org_a, "recruiter")(context)
    finally:
        database.close()


def test_state_changing_requests_require_configured_origin(client):
    test_client, _ = client
    body = {
        "email": "person@example.com",
        "display_name": "Person",
        "password": PASSWORD,
    }
    missing = test_client.post("/api/v1/auth/register", json=body)
    wrong = test_client.post(
        "/api/v1/auth/register",
        json=body,
        headers={"Origin": "https://evil.example"},
    )
    assert missing.status_code == wrong.status_code == 403
    assert missing.json()["code"] == wrong.json()["code"] == "csrf_rejected"


def test_sign_in_rotates_session_and_logout_revokes_it(client):
    test_client, _ = client
    register_and_verify(test_client)
    first = sign_in(test_client).json()
    second_response = sign_in(test_client)
    second = second_response.json()

    assert first["session"]["id"] != second["session"]["id"]
    database = connection()
    try:
        revoked = database.execute(
            "SELECT revoked_at FROM auth_sessions WHERE id = ?",
            (first["session"]["id"],),
        ).fetchone()
        assert revoked["revoked_at"] is not None
    finally:
        database.close()
    assert test_client.get("/api/v1/auth/me").status_code == 200
    assert post(test_client, "sign-out").status_code == 204
    assert test_client.get("/api/v1/auth/me").status_code == 401


def test_session_expiry_is_eight_hours(client):
    test_client, _ = client
    register_and_verify(test_client)
    database = connection()
    try:
        user = database.execute("SELECT id FROM users").fetchone()
        created = create_session(database, user["id"])
        assert SESSION_TTL == timedelta(hours=8)
        database.execute(
            """
            UPDATE auth_sessions
            SET expires_at = ?
            WHERE id = ?
            """,
            (
                isoformat(utc_now() - timedelta(seconds=1)),
                created.id,
            ),
        )
        database.commit()
        assert (
            resolve_auth_context(
                database,
                created.token,
                Settings.from_environ(),
            )
            is None
        )
    finally:
        database.close()


def test_password_reset_revokes_all_sessions_and_token_is_single_use(client):
    test_client, mail = client
    register_and_verify(test_client)
    sign_in(test_client)
    sign_in(test_client)
    forgot = post(
        test_client,
        "forgot-password",
        {"email": "recruiter@example.com"},
    )
    assert forgot.status_code == 202
    recovery_token = mail.recoveries[-1][1]
    reset = post(
        test_client,
        "reset-password",
        {"token": recovery_token, "password": "new-correct-horse"},
    )
    replay = post(
        test_client,
        "reset-password",
        {"token": recovery_token, "password": "another-correct-horse"},
    )

    assert reset.status_code == 200
    assert replay.status_code == 400
    assert replay.json()["code"] == "authentication_failed"
    assert test_client.get("/api/v1/auth/me").status_code == 401
    assert post(
        test_client,
        "sign-in",
        {"email": "recruiter@example.com", "password": PASSWORD},
    ).status_code == 401
    assert sign_in(
        test_client,
        password="new-correct-horse",
    ).status_code == 200
    assert recovery_token not in reset.text


def test_recovery_is_generic_throttled_and_absent_from_logs(client, caplog):
    test_client, mail = client
    register_and_verify(test_client)
    emails = ["person@example.com"]
    for _ in range(6):
        response = post(test_client, "forgot-password", {"email": emails[0]})
        assert response.status_code == 202
        assert response.json() == {"message": "If the account exists, instructions were sent."}
    unknown = post(
        test_client,
        "forgot-password",
        {"email": "missing@example.com"},
    )
    assert unknown.status_code == 202
    assert unknown.json() == {"message": "If the account exists, instructions were sent."}
    assert len(mail.recoveries) == 5
    database = connection()
    try:
        stored = database.execute(
            "SELECT token_hash FROM auth_password_resets"
        ).fetchall()
        raw_tokens = [token for _, token in mail.recoveries]
        assert all(hash_token(token) in {row["token_hash"] for row in stored} for token in raw_tokens)
        assert all(token not in database.iterdump() for token in raw_tokens)
    finally:
        database.close()
    assert all(token not in caplog.text for token in raw_tokens)


def test_production_disables_fixture_identity_and_requires_secure_cookie():
    settings = Settings.from_environ(
        {
            "ENVIRONMENT": "production",
            "AUTH_COOKIE_SECURE": "false",
            "AUTH_ALLOW_FIXTURE_IDENTITY": "true",
        }
    )
    assert settings.auth_cookie_secure is True
    assert settings.auth_allow_fixture_identity is False
    with pytest.raises(ApiError):
        resolve_auth_context(None, "fixture:person", settings)


def test_openapi_exposes_auth_routes_and_me_contract(client):
    test_client, _ = client
    document = test_client.get("/openapi.json").json()
    for path in (
        "/api/v1/auth/register",
        "/api/v1/auth/verify",
        "/api/v1/auth/sign-in",
        "/api/v1/auth/sign-out",
        "/api/v1/auth/me",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
    ):
        assert path in document["paths"]
    state = document["components"]["schemas"]["AuthStateResponse"]["properties"]
    assert set(state) == {"user", "memberships", "session"}
    assert set(state["user"]["properties"]) == {
        "id",
        "email",
        "display_name",
        "email_verified",
    }
    assert "candidate_id" not in str(document)


def test_auth_migration_replay_and_additive_rollback():
    database = development_connection(":memory:")
    try:
        migrate_up(database)
        migrate_up(database)
        database.execute(
            """
            INSERT INTO users (id, email, display_name, created_at, updated_at)
            VALUES ('user-1', 'person@example.com', 'Person', ?, ?)
            """,
            (isoformat(utc_now()), isoformat(utc_now())),
        )
        database.commit()
        up_path = Path("backend/migrations/postgres/0002_cast_auth.sql")
        down_path = Path("backend/migrations/postgres/0002_cast_auth.down.sql")
        apply_sql_file(database, down_path)
        assert database.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
        ).fetchone() is not None
        assert database.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='auth_sessions'"
        ).fetchone() is None
        apply_sql_file(database, up_path)
        migrate_down(database)
        migrate_up(database)
        assert database.execute(
            "SELECT COUNT(*) AS n FROM auth_credentials"
        ).fetchone()["n"] == 0
    finally:
        database.close()
