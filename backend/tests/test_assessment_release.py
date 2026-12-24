"""Focused assessment release checks for CAST-40.

Covers revision-checked publishing, invalid-configuration blocks, scheduled
lazy promotion, irreversible ending, immutable re-releases, and the auth,
CSRF, and tenant-isolation guards. Uses the same in-process TestClient
pattern as CAST-54.
"""

from __future__ import annotations

from datetime import timedelta
import json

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
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "release.db"))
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


def sign_in_and_seed(client, suffix):
    """Sign in a fresh account and grant it a recruiter membership."""
    for path, body in (
        ("register", {
            "email": f"{suffix}@example.com",
            "display_name": "Recruiter",
            "password": PASSWORD,
        }),
        ("verify", {"token": _last_verification_token()}),
        ("sign-in", {"email": f"{suffix}@example.com", "password": PASSWORD}),
    ):
        response = client.post(f"/api/v1/auth/{path}", json=body, headers=ORIGIN_HEADERS)
        assert response.status_code == 200 or response.status_code == 202
    user_id = client.get("/api/v1/auth/me").json()["user"]["id"]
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


def draft_base(org):
    return f"/api/v1/authoring/{org}/drafts"


def release_base(org):
    return f"/api/v1/authoring/{org}/assessments"


def create_draft(client, org, **overrides):
    body = {
        "title": "Frontend fundamentals",
        "description": "Screening assessment",
        "duration_minutes": 45,
        "score_threshold": 0,
        **overrides,
    }
    response = client.post(draft_base(org), json=body, headers=ORIGIN_HEADERS)
    assert response.status_code == 201, response.text
    return response.json()


def add_question(client, org, draft_id, **overrides):
    body = {
        "question_type": "short_text",
        "prompt": "What is event loop backpressure?",
        "points_max": 10,
        **overrides,
    }
    response = client.post(
        f"{draft_base(org)}/{draft_id}/questions",
        json=body,
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 201, response.text
    return response.json()


def publish(client, org, draft_id, revision):
    return client.post(
        f"{draft_base(org)}/{draft_id}/publish",
        json={"revision": revision},
        headers=ORIGIN_HEADERS,
    )


def audit_actions(org, subject_id):
    database = connection()
    try:
        rows = database.execute(
            "SELECT action, outcome FROM audit_events"
            " WHERE organization_id = ? AND subject_type = 'assessment'"
            " AND subject_id = ? ORDER BY occurred_at",
            (org, subject_id),
        ).fetchall()
        return [(row["action"], row["outcome"]) for row in rows]
    finally:
        database.close()


def test_publish_creates_immutable_release(client):
    org = sign_in_and_seed(client, "publish")
    draft = create_draft(client, org)
    add_question(client, org, draft["id"], points_max=15)
    add_question(client, org, draft["id"], points_max=10)

    response = publish(client, org, draft["id"], revision=1)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "published"
    assert body["current_version"] == 1
    assert body["draft_id"] == draft["id"]
    assert body["snapshot"]["total_points"] == 25
    assert body["snapshot"]["revision"] == 1

    detail = client.get(f"{release_base(org)}/{body['id']}")
    assert detail.status_code == 200
    assert detail.json()["snapshot"]["questions"][0]["position"] == 1

    listed = client.get(release_base(org))
    assert [item["id"] for item in listed.json()["items"]] == [body["id"]]

    updated_draft = client.get(f"{draft_base(org)}/{draft['id']}")
    assert updated_draft.json()["revision"] == 2
    assert ("assessment.publish", "success") in audit_actions(org, body["id"])


def test_publish_rejects_stale_revision(client):
    org = sign_in_and_seed(client, "stale")
    draft = create_draft(client, org)
    add_question(client, org, draft["id"])

    response = publish(client, org, draft["id"], revision=99)
    assert response.status_code == 409
    assert response.json()["code"] == "stale_draft_revision"

    database = connection()
    try:
        count = database.execute(
            "SELECT COUNT(*) AS total FROM assessments WHERE organization_id = ?",
            (org,),
        ).fetchone()["total"]
        assert count == 0
    finally:
        database.close()


def test_publish_rejects_invalid_configuration(client):
    org = sign_in_and_seed(client, "invalid")

    empty = create_draft(client, org)
    blocked = publish(client, org, empty["id"], revision=1)
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "validation_error"

    scored = create_draft(client, org)
    add_question(client, org, scored["id"], points_max=10)
    client.put(
        f"{draft_base(org)}/{scored['id']}",
        json={
            "title": "Frontend fundamentals",
            "description": "",
            "duration_minutes": 45,
            "score_threshold": 10,
            "revision": 1,
        },
        headers=ORIGIN_HEADERS,
    )
    # Remove the question directly so the draft keeps its threshold but loses points.
    database = connection()
    try:
        question_id = database.execute(
            "SELECT id FROM authoring_questions WHERE organization_id = ? AND draft_id = ?",
            (org, scored["id"]),
        ).fetchone()["id"]
        with transaction(database):
            database.execute(
                "DELETE FROM authoring_rubric_levels WHERE criterion_id IN"
                " (SELECT id FROM authoring_rubric_criteria WHERE question_id = ?)",
                (question_id,),
            )
            database.execute(
                "DELETE FROM authoring_rubric_criteria WHERE question_id = ?",
                (question_id,),
            )
            database.execute(
                "DELETE FROM authoring_questions WHERE organization_id = ? AND id = ?",
                (org, question_id),
            )
    finally:
        database.close()

    over_budget = publish(client, org, scored["id"], revision=2)
    assert over_budget.status_code == 409
    assert over_budget.json()["code"] == "validation_error"

    past = create_draft(
        client, org, scheduled_at="2020-01-01T00:00:00+00:00"
    )
    add_question(client, org, past["id"])
    assert publish(client, org, past["id"], revision=1).status_code == 409

    naive = create_draft(client, org, scheduled_at="2030-01-01T00:00:00")
    add_question(client, org, naive["id"])
    assert publish(client, org, naive["id"], revision=1).status_code == 422


def offset_iso(hours):
    """ISO-8601 UTC timestamp offset from now, for schedule tests."""
    return isoformat(utc_now() + timedelta(hours=hours))


def test_scheduled_publish_and_lazy_promotion(client):
    org = sign_in_and_seed(client, "schedule")
    draft = create_draft(client, org, scheduled_at=offset_iso(hours=1))
    add_question(client, org, draft["id"])

    response = publish(client, org, draft["id"], revision=1)
    assert response.status_code == 200
    assert response.json()["status"] == "scheduled"
    assert ("assessment.schedule", "success") in audit_actions(org, response.json()["id"])

    # Move the scheduled time into the past; the next read promotes lazily.
    database = connection()
    try:
        with transaction(database):
            database.execute(
                "UPDATE assessments SET scheduled_at = ? WHERE organization_id = ? AND id = ?",
                (offset_iso(hours=-1), org, response.json()["id"]),
            )
    finally:
        database.close()

    detail = client.get(f"{release_base(org)}/{response.json()['id']}")
    assert detail.status_code == 200
    assert detail.json()["status"] == "published"
    assert ("assessment.auto_publish", "success") in audit_actions(org, response.json()["id"])


def test_end_is_irreversible(client):
    org = sign_in_and_seed(client, "end")
    draft = create_draft(client, org)
    add_question(client, org, draft["id"])
    released = publish(client, org, draft["id"], revision=1).json()

    ended = client.post(
        f"{release_base(org)}/{released['id']}/end", headers=ORIGIN_HEADERS
    )
    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"
    assert ended.json()["ended_at"] is not None
    assert ("assessment.end", "success") in audit_actions(org, released["id"])

    again = client.post(
        f"{release_base(org)}/{released['id']}/end", headers=ORIGIN_HEADERS
    )
    assert again.status_code == 409
    assert again.json()["code"] == "release_conflict"


def test_re_release_creates_new_version_and_preserves_old(client):
    org = sign_in_and_seed(client, "version")
    draft = create_draft(client, org)
    add_question(client, org, draft["id"], points_max=10)
    first = publish(client, org, draft["id"], revision=1).json()

    database = connection()
    try:
        first_content = database.execute(
            "SELECT content FROM assessment_versions"
            " WHERE organization_id = ? AND assessment_id = ? AND version_number = 1",
            (org, first["id"]),
        ).fetchone()["content"]
    finally:
        database.close()

    client.put(
        f"{draft_base(org)}/{draft['id']}",
        json={
            "title": "Frontend fundamentals v2",
            "description": "",
            "duration_minutes": 60,
            "score_threshold": 0,
            "revision": 2,
        },
        headers=ORIGIN_HEADERS,
    )
    second = publish(client, org, draft["id"], revision=3).json()
    assert second["id"] == first["id"]
    assert second["current_version"] == 2
    assert second["snapshot"]["title"] == "Frontend fundamentals v2"
    assert second["snapshot"]["revision"] == 3

    database = connection()
    try:
        preserved = database.execute(
            "SELECT content FROM assessment_versions"
            " WHERE organization_id = ? AND assessment_id = ? AND version_number = 1",
            (org, first["id"]),
        ).fetchone()["content"]
        old = json.loads(first_content)
        assert old["title"] == "Frontend fundamentals"
        assert old["revision"] == 1
        assert preserved == first_content
    finally:
        database.close()


def test_release_routes_require_auth_membership_and_origin(client):
    org = sign_in_and_seed(client, "guard")
    draft = create_draft(client, org)
    add_question(client, org, draft["id"])

    anonymous = TestClient(app)
    assert anonymous.post(
        f"/api/v1/authoring/{org}/drafts/{draft['id']}/publish",
        json={"revision": 1},
    ).status_code == 401

    no_origin = client.post(
        f"/api/v1/authoring/{org}/drafts/{draft['id']}/publish",
        json={"revision": 1},
    )
    assert no_origin.status_code == 403
    assert no_origin.json()["code"] == "csrf_rejected"

    sign_in_and_seed(client, "guard-b")
    assert client.get(release_base(org)).status_code == 403
    assert client.get(f"{release_base(org)}/missing").status_code == 403
