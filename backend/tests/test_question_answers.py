"""Focused candidate question and answer draft checks for CAST-26.

Covers the pinned released question set, ordered navigation, written and
choice validation, optimistic per-question revision conflicts, idempotent
replays, submitted-session blocking, and the auth, CSRF, and tenant guards.
Uses the same in-process TestClient pattern as CAST-25.
"""

from __future__ import annotations

import json
import uuid

import pytest
from fastapi.testclient import TestClient

from backend.app.core.database import development_connection, migrate_up
from backend.app.main import app

ORIGIN = "http://testserver"
ORIGIN_HEADERS = {"Origin": ORIGIN}
PASSWORD = "correct-horse-battery"
STARTED_AT = "2026-12-24T00:00:00+00:00"


@pytest.fixture()
def environment(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "questions.db"))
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


def register(client, suffix, display_name="Candidate"):
    email = f"{suffix}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "display_name": display_name, "password": PASSWORD},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code in (200, 202), response.text
    response = client.post(
        "/api/v1/auth/verify",
        json={"token": _last_verification_token()},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code in (200, 202), response.text
    return email


def sign_in(client, email):
    response = client.post(
        "/api/v1/auth/sign-in",
        json={"email": email, "password": PASSWORD},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 200, response.text
    return client.get("/api/v1/auth/me").json()["user"]["id"]


def _snapshot(with_choices=True):
    snapshot = {
        "title": "Bracket combinations",
        "description": "Enumerate distinct bracket combinations.",
        "duration_minutes": 30,
        "questions": [
            {
                "id": "question-written",
                "question_type": "long_text",
                "prompt": "Explain your approach.",
                "position": 1,
                "points_max": 10,
                "requirements": "Plain text only.",
                "ai_policy_enabled": False,
                "rubric": [],
            },
            {
                "id": "question-choice",
                "question_type": "multiple_choice",
                "prompt": "Pick the canonical form.",
                "position": 2,
                "points_max": 5,
                "requirements": "",
                "ai_policy_enabled": False,
                "rubric": [],
            },
        ],
    }
    if with_choices:
        snapshot["questions"][1]["choices"] = [
            {"id": "option-a", "label": "Option A"},
            {"id": "option-b", "label": "Option B"},
        ]
    return snapshot


def seed_session(user_id, *, submitted=False, with_choices=True):
    active = connection()
    now = STARTED_AT
    organization_id = str(uuid.uuid4())
    assessment_id = str(uuid.uuid4())
    version_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    active.execute(
        "INSERT INTO organizations (id, name, slug, status, created_at, updated_at)"
        " VALUES (?, ?, ?, 'active', ?, ?)",
        (organization_id, "Tenant", f"tenant-{organization_id}", now, now),
    )
    active.execute(
        "INSERT INTO assessments"
        " (organization_id, id, title, status, current_version, draft_id,"
        " scheduled_at, ended_at, created_at, updated_at)"
        " VALUES (?, ?, ?, 'published', 1, NULL, NULL, NULL, ?, ?)",
        (organization_id, assessment_id, "Bracket combinations", now, now),
    )
    active.execute(
        "INSERT INTO assessment_versions"
        " (organization_id, id, assessment_id, version_number, content, created_at)"
        " VALUES (?, ?, ?, 1, ?, ?)",
        (
            organization_id,
            version_id,
            assessment_id,
            json.dumps(_snapshot(with_choices), sort_keys=True),
            now,
        ),
    )
    active.execute(
        "INSERT INTO sessions"
        " (organization_id, id, assessment_version_id, candidate_user_id,"
        " invitation_id, status, draft_content, started_at, submitted_at, updated_at)"
        " VALUES (?, ?, ?, ?, NULL, 'started', NULL, ?, ?, ?)",
        (
            organization_id,
            session_id,
            version_id,
            user_id,
            now,
            now if submitted else None,
            now,
        ),
    )
    active.commit()
    active.close()
    return session_id


def questions_url(session_id):
    return f"/api/v1/sessions/{session_id}/questions"


def answer_url(session_id, question_id):
    return f"{questions_url(session_id)}/{question_id}"


def test_questions_require_authentication(client):
    response = client.get(questions_url(str(uuid.uuid4())))
    assert response.status_code == 401


def test_unknown_session_is_safe_not_found(client):
    sign_in(client, register(client, "candidate-one"))
    response = client.get(questions_url(str(uuid.uuid4())))
    assert response.status_code == 404


def test_session_of_another_candidate_is_forbidden(client):
    register(client, "candidate-owner")
    owner_id = sign_in(client, "candidate-owner@example.com")
    session_id = seed_session(owner_id)
    sign_in(client, register(client, "candidate-other"))
    response = client.get(questions_url(session_id))
    assert response.status_code == 403
    assert response.json()["code"] == "session_forbidden"


def test_questions_are_pinned_and_ordered(client):
    user_id = sign_in(client, register(client, "candidate-pinned"))
    session_id = seed_session(user_id)
    body = client.get(questions_url(session_id)).json()
    assert body["title"] == "Bracket combinations"
    assert body["duration_minutes"] == 30
    assert body["deadline"] == "2026-12-24T00:30:00+00:00"
    assert body["server_time"]
    assert body["submitted"] is False
    assert body["progress"] == {"answered": 0, "total": 2}
    assert [item["position"] for item in body["questions"]] == [1, 2]
    assert body["questions"][0]["answer_kind"] == "written"
    assert body["questions"][1]["answer_kind"] == "choice"
    assert body["questions"][1]["choices"][0]["id"] == "option-a"


def test_written_answer_persists_across_refresh(client):
    user_id = sign_in(client, register(client, "candidate-written"))
    session_id = seed_session(user_id)
    response = client.put(
        answer_url(session_id, "question-written"),
        json={"revision": 0, "kind": "written", "text": "First approach."},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 200, response.text
    assert response.json()["draft"]["revision"] == 1
    reloaded = client.get(questions_url(session_id)).json()
    assert reloaded["questions"][0]["draft"]["text"] == "First approach."
    assert reloaded["progress"] == {"answered": 1, "total": 2}
    response = client.put(
        answer_url(session_id, "question-written"),
        json={"revision": 1, "kind": "written", "text": "Revised approach."},
        headers=ORIGIN_HEADERS,
    )
    assert response.json()["draft"]["revision"] == 2


def test_stale_revision_is_rejected(client):
    user_id = sign_in(client, register(client, "candidate-stale"))
    session_id = seed_session(user_id)
    for revision in (0, 0):
        response = client.put(
            answer_url(session_id, "question-written"),
            json={"revision": revision, "kind": "written", "text": "Draft."},
            headers=ORIGIN_HEADERS,
        )
    assert response.status_code == 409
    assert response.json()["code"] == "stale_question_draft_revision"


def test_idempotent_replay_returns_current_state(client):
    user_id = sign_in(client, register(client, "candidate-replay"))
    session_id = seed_session(user_id)
    body = {"revision": 0, "kind": "written", "text": "Stable answer."}
    first = client.put(answer_url(session_id, "question-written"), json=body, headers=ORIGIN_HEADERS)
    assert first.json()["draft"]["revision"] == 1
    replay_body = {"revision": 1, "kind": "written", "text": "Stable answer."}
    replay = client.put(
        answer_url(session_id, "question-written"),
        json=replay_body,
        headers=ORIGIN_HEADERS,
    )
    assert replay.status_code == 200
    assert replay.json()["draft"]["revision"] == 1


def test_written_length_is_capped(client):
    user_id = sign_in(client, register(client, "candidate-length"))
    session_id = seed_session(user_id)
    response = client.put(
        answer_url(session_id, "question-written"),
        json={"revision": 0, "kind": "written", "text": "x" * 10001},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 422
    response = client.put(
        answer_url(session_id, "question-written"),
        json={"revision": 0, "kind": "written", "text": "x" * 10000},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 200


def test_choice_must_match_released_options(client):
    user_id = sign_in(client, register(client, "candidate-choice"))
    session_id = seed_session(user_id)
    response = client.put(
        answer_url(session_id, "question-choice"),
        json={"revision": 0, "kind": "choice", "choice_id": "option-z"},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 422
    response = client.put(
        answer_url(session_id, "question-choice"),
        json={"revision": 0, "kind": "written", "text": "Wrong kind."},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 422
    response = client.put(
        answer_url(session_id, "question-choice"),
        json={"revision": 0, "kind": "choice", "choice_id": "option-b"},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 200
    assert response.json()["draft"]["choice_id"] == "option-b"


def test_choice_without_options_is_unavailable(client):
    user_id = sign_in(client, register(client, "candidate-nochoices"))
    session_id = seed_session(user_id, with_choices=False)
    response = client.put(
        answer_url(session_id, "question-choice"),
        json={"revision": 0, "kind": "choice", "choice_id": "option-a"},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 422


def test_submitted_session_blocks_writes(client):
    user_id = sign_in(client, register(client, "candidate-submitted"))
    session_id = seed_session(user_id, submitted=True)
    response = client.get(questions_url(session_id)).json()
    assert response["submitted"] is True
    response = client.put(
        answer_url(session_id, "question-written"),
        json={"revision": 0, "kind": "written", "text": "Too late."},
        headers=ORIGIN_HEADERS,
    )
    assert response.status_code == 409
    assert response.json()["code"] == "session_submitted"


def test_answer_update_requires_same_origin(client):
    user_id = sign_in(client, register(client, "candidate-csrf"))
    session_id = seed_session(user_id)
    response = client.put(
        answer_url(session_id, "question-written"),
        json={"revision": 0, "kind": "written", "text": "No origin."},
    )
    assert response.status_code == 403
