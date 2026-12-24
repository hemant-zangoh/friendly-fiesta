"""Focused candidate readiness checks for CAST-25.

Covers the invitation probe (auth, wrong owner, revoked/expired), consent
idempotence, device-check persistence across refresh, the gated Start
authorization, the closed-assessment card, and the guarantee that readiness
never creates an attempt. Uses the same in-process TestClient pattern as
CAST-29.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app.core.auth import isoformat, utc_now
from backend.app.core.database import development_connection, migrate_up, transaction
from backend.app.main import app

ORIGIN = "http://testserver"
ORIGIN_HEADERS = {"Origin": ORIGIN}
PASSWORD = "correct-horse-battery"


@pytest.fixture()
def environment(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "readiness.db"))
    monkeypatch.setenv("AUTH_TRUSTED_ORIGIN", ORIGIN)
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "false")
    monkeypatch.setenv("AUTH_ALLOW_FIXTURE_IDENTITY", "false")
    connection = development_connection()
    migrate_up(connection)
    connection.close()


@pytest.fixture()
def client(environment):
    with TestClient(app) as test_client:
        yield test_client


def connection():
    return development_connection()


class CaptureMail:
    def __init__(self):
        self.verifications = []

    def send_verification(self, email, token):
        self.verifications.append((email, token))

    def send_password_recovery(self, email, token):
        self.verifications.append((email, token))


@pytest.fixture(autouse=True)
def mail_port():
    mail = CaptureMail()
    from backend.app.core.deps import get_mail_port

    app.dependency_overrides[get_mail_port] = lambda: mail
    yield
    app.dependency_overrides.clear()


def _last_verification_token():
    from backend.app.core.deps import get_mail_port

    mail = app.dependency_overrides[get_mail_port]()
    return mail.verifications[-1][1]


def register_and_sign_in(client, suffix, display_name="Recruiter"):
    email = f"{suffix}@example.com"
    for path, body in (
        ("register", {
            "email": email,
            "display_name": display_name,
            "password": PASSWORD,
        }),
        ("verify", {"token": _last_verification_token()}),
        ("sign-in", {"email": email, "password": PASSWORD}),
    ):
        response = client.post(f"/api/v1/auth/{path}", json=body, headers=ORIGIN_HEADERS)
        assert response.status_code in (200, 202), response.text
    return client.get("/api/v1/auth/me").json()["user"]["id"]


def seed_organization(client, suffix, user_id):
    organization_id = f"org-{suffix}"
    now = isoformat(utc_now())
    database = connection()
    try:
        with transaction(database):
            database.execute(
                "INSERT INTO organizations (id, name, slug, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (organization_id, f"Org {suffix}", f"{organization_id}-slug", now, now),
            )
            database.execute(
                "INSERT INTO roles (organization_id, id, name, created_at, updated_at)"
                " VALUES (?, ?, 'recruiter', ?, ?)",
                (organization_id, f"role-{suffix}", now, now),
            )
            database.execute(
                "INSERT INTO memberships (organization_id, id, user_id, role_id,"
                " created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (organization_id, f"member-{suffix}", user_id, f"role-{suffix}", now, now),
            )
    finally:
        database.close()
    return organization_id


def sign_in_recruiter(client, suffix):
    user_id = register_and_sign_in(client, suffix)
    return seed_organization(client, suffix, user_id)


def publish_release(client, org, title="Frontend fundamentals"):
    draft = client.post(
        f"/api/v1/authoring/{org}/drafts",
        json={
            "title": title,
            "description": "Screening assessment",
            "duration_minutes": 45,
            "score_threshold": 0,
        },
        headers=ORIGIN_HEADERS,
    ).json()
    client.post(
        f"/api/v1/authoring/{org}/drafts/{draft['id']}/questions",
        json={"question_type": "short_text", "prompt": "Why API design?", "points_max": 10},
        headers=ORIGIN_HEADERS,
    )
    return client.post(
        f"/api/v1/authoring/{org}/drafts/{draft['id']}/publish",
        json={"revision": 1},
        headers=ORIGIN_HEADERS,
    ).json()


def sign_in_existing(client, suffix):
    response = client.post(
        "/api/v1/auth/sign-in",
        json={"email": f"{suffix}@example.com", "password": PASSWORD},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code in (200, 202), response.text


def readiness_base(invitation_id):
    return f"/api/v1/readiness/{invitation_id}"


def invite_and_accept(client, org, email, suffix):
    """Issue an invitation and accept it as a fresh candidate account."""
    release = publish_release(client, org)
    issued = client.post(
        f"/api/v1/invitations/{org}/invitations",
        json={"assessment_id": release["id"], "candidate_email": email},
        headers=ORIGIN_HEADERS,
    ).json()
    register_and_sign_in(client, suffix, display_name="Candidate")
    accepted = client.post(
        f"/api/v1/invitations/{org}/invitations/accept",
        json={"token": issued["token"]},
        headers=ORIGIN_HEADERS,
    )
    assert accepted.status_code == 200, accepted.text
    return issued["id"]


def test_status_requires_auth_and_rejects_wrong_owner(client):
    org = sign_in_recruiter(client, "owner")
    invitation_id = invite_and_accept(client, org, "candidate@example.com", "cand")

    anonymous = TestClient(app)
    assert anonymous.get(readiness_base(invitation_id) + "/status").status_code == 401

    register_and_sign_in(client, "intruder", display_name="Intruder")
    wrong = client.get(readiness_base(invitation_id) + "/status")
    assert wrong.status_code == 403
    assert wrong.json()["code"] == "readiness_forbidden"

    sign_in_existing(client, "cand")
    status = client.get(readiness_base(invitation_id) + "/status")
    assert status.status_code == 200, status.text
    body = status.json()
    assert body["outcome"] == "ready"
    assert body["title"] == "Frontend fundamentals"
    assert body["duration_minutes"] == 45
    assert body["question_count"] == 1
    assert body["consent"]["state"] == "not_given"
    assert body["device_check"]["state"] == "pending"
    assert body["start_authorized"] is False


def test_revoked_and_expired_invitations_are_one_safe_unavailable(client):
    org = sign_in_recruiter(client, "unavailable")
    invitation_id = invite_and_accept(client, org, "candidate@example.com", "cand")

    database = connection()
    try:
        with transaction(database):
            database.execute(
                "UPDATE candidate_invitations SET status = 'revoked'"
                " WHERE id = ?",
                (invitation_id,),
            )
    finally:
        database.close()
    revoked = client.get(readiness_base(invitation_id) + "/status")
    assert revoked.status_code == 410
    assert revoked.json()["code"] == "invitation_unavailable"

    database = connection()
    try:
        past = isoformat(utc_now() - timedelta(hours=1))
        with transaction(database):
            database.execute(
                "UPDATE candidate_invitations"
                " SET status = 'accepted', expires_at = ? WHERE id = ?",
                (past, invitation_id),
            )
    finally:
        database.close()
    expired = client.get(readiness_base(invitation_id) + "/status")
    assert expired.status_code == 410
    mutation = client.post(
        readiness_base(invitation_id) + "/consent",
        json={"revision": 1},
        headers=ORIGIN_HEADERS,
    )
    assert mutation.status_code == 410


def test_consent_repeat_is_idempotent_and_audited(client):
    org = sign_in_recruiter(client, "consent")
    invitation_id = invite_and_accept(client, org, "candidate@example.com", "cand")

    first = client.post(
        readiness_base(invitation_id) + "/consent",
        json={"revision": 1},
        headers=ORIGIN_HEADERS,
    )
    assert first.status_code == 200, first.text
    consent = first.json()["consent"]
    assert consent["state"] == "given"
    assert consent["revision"] == 1
    assert consent["consented_at"] is not None
    repeat = client.post(
        readiness_base(invitation_id) + "/consent",
        json={"revision": 1},
        headers=ORIGIN_HEADERS,
    )
    assert repeat.json()["consent"]["revision"] == 1

    database = connection()
    try:
        rows = database.execute(
            "SELECT COUNT(*) AS total FROM audit_events"
            " WHERE subject_type = 'readiness' AND action = 'readiness.consent'",
        ).fetchone()
    finally:
        database.close()
    assert rows["total"] == 1


def test_device_check_persists_and_gates_start(client):
    org = sign_in_recruiter(client, "device")
    invitation_id = invite_and_accept(client, org, "candidate@example.com", "cand")

    denied = client.post(
        readiness_base(invitation_id) + "/start-authorization",
        headers=ORIGIN_HEADERS,
    )
    assert denied.status_code == 200
    assert denied.json()["start_authorized"] is False
    assert denied.json()["handoff"] == "pending_cast_55"

    failed = client.post(
        readiness_base(invitation_id) + "/device-check",
        json={"passed": False},
        headers=ORIGIN_HEADERS,
    )
    assert failed.json()["device_check"]["state"] == "failed"

    client.post(
        readiness_base(invitation_id) + "/consent",
        json={"revision": 1},
        headers=ORIGIN_HEADERS,
    )
    refreshed = client.get(readiness_base(invitation_id) + "/status").json()
    assert refreshed["device_check"]["state"] == "failed"
    assert refreshed["start_authorized"] is False

    client.post(
        readiness_base(invitation_id) + "/device-check",
        json={"passed": True},
        headers=ORIGIN_HEADERS,
    )
    client.post(
        readiness_base(invitation_id) + "/practice",
        headers=ORIGIN_HEADERS,
    )
    authorized = client.post(
        readiness_base(invitation_id) + "/start-authorization",
        headers=ORIGIN_HEADERS,
    ).json()
    assert authorized["start_authorized"] is True
    assert authorized["start_authorized_at"] is not None
    assert authorized["practice"]["state"] == "completed"

    database = connection()
    try:
        attempts = database.execute(
            "SELECT name FROM sqlite_master WHERE name LIKE '%attempt%'",
        ).fetchall()
    finally:
        database.close()
    assert [row["name"] for row in attempts] == []


def test_closed_assessment_renders_closed_card_with_timestamp(client):
    org = sign_in_recruiter(client, "closed")
    invitation_id = invite_and_accept(client, org, "candidate@example.com", "cand")

    database = connection()
    try:
        with transaction(database):
            database.execute(
                "UPDATE assessments SET status = 'ended',"
                " ended_at = ? WHERE organization_id = ?",
                (isoformat(utc_now()), org),
            )
    finally:
        database.close()

    status = client.get(readiness_base(invitation_id) + "/status")
    assert status.status_code == 200
    body = status.json()
    assert body["outcome"] == "closed"
    assert body["closed_at"] is not None

    mutation = client.post(
        readiness_base(invitation_id) + "/consent",
        json={"revision": 1},
        headers=ORIGIN_HEADERS,
    )
    assert mutation.status_code == 410
