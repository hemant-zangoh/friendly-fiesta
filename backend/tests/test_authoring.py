"""Focused assessment authoring checks for CAST-54.

Covers draft CRUD with optimistic revisions, question-bank validation and
reordering, the CAST-40 snapshot contract, and tenant isolation. Uses the
same in-process TestClient pattern as CAST-24.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.core.auth import AUTH_COOKIE_NAME, isoformat, utc_now
from backend.app.core.database import development_connection, migrate_up, transaction
from backend.app.main import app

ORIGIN = "http://testserver"
ORIGIN_HEADERS = {"Origin": ORIGIN}
PASSWORD = "correct-horse-battery"


@pytest.fixture()
def environment(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "authoring.db"))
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


def _last_verification_token():
    from backend.app.core.deps import get_mail_port

    mail = app.dependency_overrides[get_mail_port]()
    return mail.verifications[-1][1]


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


def base(org):
    return f"/api/v1/authoring/{org}/drafts"


def create_draft(client, org, **overrides):
    body = {
        "title": "Frontend fundamentals",
        "description": "Screening assessment",
        "duration_minutes": 45,
        "score_threshold": 0,
        **overrides,
    }
    response = client.post(base(org), json=body, headers=ORIGIN_HEADERS)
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
        f"{base(org)}/{draft_id}/questions", json=body, headers=ORIGIN_HEADERS
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_draft_crud_and_stale_revision(client):
    org = sign_in_and_seed(client, "crud")
    draft = create_draft(client, org)
    assert draft["revision"] == 1

    listed = client.get(base(org))
    assert [item["id"] for item in listed.json()] == [draft["id"]]

    updated = client.put(
        f"{base(org)}/{draft['id']}",
        json={
            "title": "Renamed assessment",
            "description": "",
            "duration_minutes": 60,
            "score_threshold": 0,
            "revision": 1,
        },
        headers=ORIGIN_HEADERS,
    )
    assert updated.status_code == 200
    assert updated.json()["revision"] == 2

    stale = client.put(
        f"{base(org)}/{draft['id']}",
        json={
            "title": "Stale write",
            "description": "",
            "duration_minutes": 60,
            "score_threshold": 0,
            "revision": 1,
        },
        headers=ORIGIN_HEADERS,
    )
    assert stale.status_code == 409
    assert stale.json()["code"] == "stale_draft_revision"

    assert client.delete(f"{base(org)}/{draft['id']}", headers=ORIGIN_HEADERS).status_code == 204
    assert client.get(f"{base(org)}/{draft['id']}").status_code == 404


def test_question_validation_and_threshold(client):
    org = sign_in_and_seed(client, "validate")
    draft = create_draft(client, org)

    invalid_type = client.post(
        f"{base(org)}/{draft['id']}/questions",
        json={"question_type": "video", "prompt": "Nope", "points_max": 1},
        headers=ORIGIN_HEADERS,
    )
    assert invalid_type.status_code == 422

    over_budget = client.post(
        f"{base(org)}/{draft['id']}/questions",
        json={
            "question_type": "rubric",
            "prompt": "Rate the answer",
            "points_max": 5,
            "rubric": [{
                "label": "Depth",
                "levels": [{"max_points": 9, "description": "Strong"}],
            }],
        },
        headers=ORIGIN_HEADERS,
    )
    assert over_budget.status_code == 422

    scored = add_question(
        client,
        org,
        draft["id"],
        question_type="rubric",
        prompt="Rate the answer",
        points_max=5,
        rubric=[{
            "label": "Depth",
            "levels": [{"max_points": 5, "description": "Strong"}],
        }],
    )
    shrunk = client.put(
        f"{base(org)}/{draft['id']}/questions/{scored['id']}",
        json={"points_max": 2},
        headers=ORIGIN_HEADERS,
    )
    assert shrunk.status_code == 422

    add_question(client, org, draft["id"], points_max=10)
    too_high = client.put(
        f"{base(org)}/{draft['id']}",
        json={
            "title": "Frontend fundamentals",
            "description": "",
            "duration_minutes": 45,
            "score_threshold": 50,
            "revision": 1,
        },
        headers=ORIGIN_HEADERS,
    )
    assert too_high.status_code == 422

    snapshot = client.get(f"{base(org)}/{draft['id']}/snapshot")
    assert snapshot.status_code == 200
    assert snapshot.json()["total_points"] == 15
    assert [item["position"] for item in snapshot.json()["questions"]] == [1, 2]


def test_reorder_is_atomic_and_complete(client):
    org = sign_in_and_seed(client, "reorder")
    draft = create_draft(client, org)
    first = add_question(client, org, draft["id"], prompt="First")
    second = add_question(client, org, draft["id"], prompt="Second")
    third = add_question(client, org, draft["id"], prompt="Third")

    reordered = client.put(
        f"{base(org)}/{draft['id']}/questions/order",
        json={"question_ids": [third["id"], first["id"], second["id"]]},
        headers=ORIGIN_HEADERS,
    )
    assert reordered.status_code == 200
    assert [item["position"] for item in reordered.json()] == [1, 2, 3]
    assert [item["id"] for item in reordered.json()] == [
        third["id"],
        first["id"],
        second["id"],
    ]

    partial = client.put(
        f"{base(org)}/{draft['id']}/questions/order",
        json={"question_ids": [first["id"], second["id"]]},
        headers=ORIGIN_HEADERS,
    )
    assert partial.status_code == 422

    detail = client.get(f"{base(org)}/{draft['id']}")
    assert detail.json()["questions"][0]["prompt"] == "Third"


def test_another_workspace_cannot_touch_drafts(client):
    org = sign_in_and_seed(client, "tenant-a")
    draft = create_draft(client, org)
    sign_in_and_seed(client, "tenant-b")
    # Sign-in replaced the cookie; tenant-b has no membership in tenant-a.
    response = client.get(f"{base(org)}/{draft['id']}")
    assert response.status_code == 403
    assert response.json()["code"] == "membership_required"
