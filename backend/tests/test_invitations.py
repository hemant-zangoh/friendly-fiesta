"""Focused candidate invitation checks for CAST-29.

Covers tenant-bound issuance against an immutable release, deduplication,
bulk partial success and replay, token rotation, remind/revoke, expiry,
email-bound accept, cross-tenant safety, and the auth, CSRF, and role
guards. Uses the same in-process TestClient pattern as CAST-40.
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
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "invitations.db"))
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
    """Create a draft with one question and publish it; return the release."""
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


def invitations_base(org):
    return f"/api/v1/invitations/{org}/invitations"


def issue(client, org, assessment_id, email, **overrides):
    response = client.post(
        invitations_base(org),
        json={
            "assessment_id": assessment_id,
            "candidate_email": email,
            **overrides,
        },
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 201, response.text
    return response.json()


def audit_actions(org, subject_id):
    database = connection()
    try:
        rows = database.execute(
            "SELECT action, outcome FROM audit_events"
            " WHERE organization_id = ? AND subject_type = 'invitation'"
            " AND subject_id = ? ORDER BY occurred_at",
            (org, subject_id),
        ).fetchall()
        return [(row["action"], row["outcome"]) for row in rows]
    finally:
        database.close()


def offset_iso(hours):
    return isoformat(utc_now() + timedelta(hours=hours))


def test_create_binds_release_and_audits(client):
    org = sign_in_recruiter(client, "issue")
    release = publish_release(client, org)

    body = issue(client, org, release["id"], "Candidate.One@Example.com",
                 group_label="Frontend pool", expires_at=offset_iso(hours=24))
    assert body["status"] == "invited"
    assert body["candidate_email"] == "candidate.one@example.com"
    assert body["assessment_id"] == release["id"]
    assert body["release_version"] == release["current_version"]
    assert body["group_label"] == "Frontend pool"
    assert body["delivery_state"] == "pending"
    assert "token" in body and len(body["token"]) >= 20

    database = connection()
    try:
        row = database.execute(
            "SELECT token_hash FROM candidate_invitations"
            " WHERE organization_id = ? AND id = ?",
            (org, body["id"]),
        ).fetchone()
        assert row["token_hash"] != body["token"]
    finally:
        database.close()

    listed = client.get(invitations_base(org), params={"assessment_id": release["id"]})
    assert [item["id"] for item in listed.json()["items"]] == [body["id"]]
    assert ("invitation.issue", "success") in audit_actions(org, body["id"])


def test_duplicate_issue_conflicts_and_bulk_replay_is_idempotent(client):
    org = sign_in_recruiter(client, "dedupe")
    release = publish_release(client, org)

    issue(client, org, release["id"], "dup@example.com")
    conflict = client.post(
        invitations_base(org),
        json={"assessment_id": release["id"], "candidate_email": "dup@example.com"},
        headers=ORIGIN_HEADERS,
    )
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "invitation_conflict"

    bulk_body = {
        "assessment_id": release["id"],
        "candidates": [
            {"email": "bulk-a@example.com"},
            {"email": "dup@example.com"},
            {"email": "not-an-email"},
        ],
    }
    first = client.post(
        f"{invitations_base(org)}/bulk", json=bulk_body, headers=ORIGIN_HEADERS
    )
    assert first.status_code == 200, first.text
    first_body = first.json()
    statuses = [item["status"] for item in first_body["items"]]
    assert statuses == ["created", "duplicate", "failed"]
    assert (first_body["created"], first_body["duplicates"], first_body["failed"]) == (1, 1, 1)

    replay = client.post(
        f"{invitations_base(org)}/bulk", json=bulk_body, headers=ORIGIN_HEADERS
    )
    replay_statuses = [item["status"] for item in replay.json()["items"]]
    assert replay_statuses == ["duplicate", "duplicate", "failed"]


def test_resend_rotates_token_and_remind_records_intent(client):
    org = sign_in_recruiter(client, "rotate")
    release = publish_release(client, org)
    original = issue(client, org, release["id"], "rotate@example.com")

    rotated = client.post(
        f"{invitations_base(org)}/{original['id']}/resend", headers=ORIGIN_HEADERS
    )
    assert rotated.status_code == 200, rotated.text
    rotated_body = rotated.json()
    assert rotated_body["token"] != original["token"]
    assert rotated_body["token_rotations"] == 1
    assert ("invitation.resend", "success") in audit_actions(org, original["id"])

    reminded = client.post(
        f"{invitations_base(org)}/{original['id']}/remind", headers=ORIGIN_HEADERS
    )
    assert reminded.status_code == 200
    assert reminded.json()["last_reminded_at"] is not None
    assert reminded.json()["token_rotations"] == 1
    assert ("invitation.remind", "success") in audit_actions(org, original["id"])


def test_revoke_expiry_and_accept_binding(client):
    org = sign_in_recruiter(client, "lifecycle")
    release = publish_release(client, org)
    invited = issue(client, org, release["id"], "candidate@example.com")
    candidate_id = register_and_sign_in(client, "candidate", display_name="Candidate")

    accepted = client.post(
        f"{invitations_base(org)}/accept",
        json={"token": invited["token"]},
        headers=ORIGIN_HEADERS,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"
    assert accepted.json()["candidate_user_id"] == candidate_id
    assert ("invitation.accept", "success") in audit_actions(org, invited["id"])

    reused = client.post(
        f"{invitations_base(org)}/accept",
        json={"token": invited["token"]},
        headers=ORIGIN_HEADERS,
    )
    assert reused.status_code == 410
    assert reused.json()["code"] == "invitation_unavailable"

    # Return the shared client to the recruiter identity for the next steps.
    sign_back = client.post(
        "/api/v1/auth/sign-in",
        json={"email": "lifecycle@example.com", "password": PASSWORD},
        headers=ORIGIN_HEADERS,
    )
    assert sign_back.status_code == 200

    revoked = issue(client, org, release["id"], "revoked@example.com")
    revoke_response = client.post(
        f"{invitations_base(org)}/{revoked['id']}/revoke", headers=ORIGIN_HEADERS
    )
    assert revoke_response.status_code == 200
    assert revoke_response.json()["status"] == "revoked"
    assert ("invitation.revoke", "success") in audit_actions(org, revoked["id"])

    denied = client.post(
        f"{invitations_base(org)}/accept",
        json={"token": revoked["token"]},
        headers=ORIGIN_HEADERS,
    )
    assert denied.status_code == 410

    expiring = issue(client, org, release["id"], "expiring@example.com",
                     expires_at=offset_iso(hours=1))
    database = connection()
    try:
        with transaction(database):
            database.execute(
                "UPDATE candidate_invitations SET expires_at = ?"
                " WHERE organization_id = ? AND id = ?",
                (offset_iso(hours=-1), org, expiring["id"]),
            )
    finally:
        database.close()
    expired = client.post(
        f"{invitations_base(org)}/accept",
        json={"token": expiring["token"]},
        headers=ORIGIN_HEADERS,
    )
    assert expired.status_code == 410
    assert expired.json()["code"] == "invitation_unavailable"


def test_accept_rejects_email_mismatch_and_cross_tenant_tokens(client):
    org = sign_in_recruiter(client, "isolation")
    release = publish_release(client, org)
    invited = issue(client, org, release["id"], "owner@example.com")
    register_and_sign_in(client, "intruder", display_name="Intruder")

    mismatch = client.post(
        f"{invitations_base(org)}/accept",
        json={"token": invited["token"]},
        headers=ORIGIN_HEADERS,
    )
    assert mismatch.status_code == 410
    assert mismatch.json()["code"] == "invitation_unavailable"

    other_org = sign_in_recruiter(client, "isolation-b")
    cross_tenant = client.post(
        f"{invitations_base(other_org)}/accept",
        json={"token": invited["token"]},
        headers=ORIGIN_HEADERS,
    )
    assert cross_tenant.status_code == 410
    assert cross_tenant.json()["message"] == mismatch.json()["message"]


def test_expiry_validation_and_ended_release_block_issue(client):
    org = sign_in_recruiter(client, "expiry")
    release = publish_release(client, org)

    naive = client.post(
        invitations_base(org),
        json={
            "assessment_id": release["id"],
            "candidate_email": "naive@example.com",
            "expires_at": "2030-01-01T00:00:00",
        },
        headers=ORIGIN_HEADERS,
    )
    assert naive.status_code == 422

    past = client.post(
        invitations_base(org),
        json={
            "assessment_id": release["id"],
            "candidate_email": "past@example.com",
            "expires_at": offset_iso(hours=-1),
        },
        headers=ORIGIN_HEADERS,
    )
    assert past.status_code == 422

    client.post(
        f"/api/v1/authoring/{org}/assessments/{release['id']}/end",
        headers=ORIGIN_HEADERS,
    )
    ended = client.post(
        invitations_base(org),
        json={"assessment_id": release["id"], "candidate_email": "ended@example.com"},
        headers=ORIGIN_HEADERS,
    )
    assert ended.status_code == 409
    assert ended.json()["code"] == "release_conflict"


def test_routes_require_auth_membership_role_and_origin(client):
    org = sign_in_recruiter(client, "guard")
    release = publish_release(client, org)
    invited = issue(client, org, release["id"], "guard@example.com")

    anonymous = TestClient(app)
    assert anonymous.get(invitations_base(org)).status_code == 401
    assert anonymous.post(
        f"{invitations_base(org)}/accept", json={"token": invited["token"]}
    ).status_code == 401

    no_origin = client.post(
        invitations_base(org),
        json={"assessment_id": release["id"], "candidate_email": "x@example.com"},
    )
    assert no_origin.status_code == 403
    assert no_origin.json()["code"] == "csrf_rejected"

    candidate_id = register_and_sign_in(client, "guard-candidate", display_name="Cand")
    assert client.get(invitations_base(org)).status_code == 403
    denied = client.post(
        invitations_base(org),
        json={"assessment_id": release["id"], "candidate_email": "y@example.com"},
        headers=ORIGIN_HEADERS,
    )
    assert denied.status_code == 403
    assert denied.json()["code"] == "membership_required"
