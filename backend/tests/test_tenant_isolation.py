"""Tenant isolation checks for CAST-23.

Verifies the tenant-scoped foundation schema in
backend/migrations/postgres/0001_cast_foundation.sql: scoped queries,
cross-tenant foreign key rejection, membership scoping, and clean
up/down/up migration replay. Uses only stdlib sqlite3 plus pytest.
"""

import sqlite3

import pytest

from backend.app.core.database import (
    development_connection,
    migrate_down,
    migrate_up,
    transaction,
)

ORG_A = "org-alpha"
ORG_B = "org-beta"


@pytest.fixture()
def connection():
    conn = development_connection(":memory:")
    migrate_up(conn)
    yield conn
    conn.close()


def seed_tenant(conn: sqlite3.Connection, org_id: str, suffix: str) -> dict:
    """Seed one tenant: org, users, role, membership, assessment chain."""
    with transaction(conn) as active:
        active.execute(
            "INSERT INTO organizations (id, name, slug, created_at, updated_at)"
            " VALUES (?, ?, ?, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')",
            (org_id, f"Org {suffix}", f"{org_id}-slug"),
        )
        active.execute(
            "INSERT INTO users (id, email, display_name, created_at, updated_at)"
            " VALUES (?, ?, ?, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')",
            (f"user-{suffix}", f"{suffix}@example.com", f"User {suffix}"),
        )
        active.execute(
            "INSERT INTO roles (organization_id, id, name, created_at, updated_at)"
            " VALUES (?, ?, 'recruiter', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')",
            (org_id, f"role-{suffix}"),
        )
        active.execute(
            "INSERT INTO memberships (organization_id, id, user_id, role_id,"
            " created_at, updated_at)"
            " VALUES (?, ?, ?, ?, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')",
            (org_id, f"member-{suffix}", f"user-{suffix}", f"role-{suffix}"),
        )
        active.execute(
            "INSERT INTO assessments (organization_id, id, title, created_at,"
            " updated_at) VALUES (?, ?, ?, '2026-01-01T00:00:00Z',"
            " '2026-01-01T00:00:00Z')",
            (org_id, f"assessment-{suffix}", f"Assessment {suffix}"),
        )
        active.execute(
            "INSERT INTO assessment_versions (organization_id, id, assessment_id,"
            " version_number, content, created_at)"
            " VALUES (?, ?, ?, 1, '{}', '2026-01-01T00:00:00Z')",
            (org_id, f"version-{suffix}", f"assessment-{suffix}"),
        )
        active.execute(
            "INSERT INTO questions (organization_id, id, assessment_version_id,"
            " question_type, prompt, position, created_at)"
            " VALUES (?, ?, ?, 'text', 'Describe a project.', 1,"
            " '2026-01-01T00:00:00Z')",
            (org_id, f"question-{suffix}", f"version-{suffix}"),
        )
        active.execute(
            "INSERT INTO sessions (organization_id, id, assessment_version_id,"
            " candidate_user_id, status, started_at, updated_at)"
            " VALUES (?, ?, ?, ?, 'started', '2026-01-01T00:00:00Z',"
            " '2026-01-01T00:00:00Z')",
            (org_id, f"session-{suffix}", f"version-{suffix}", f"user-{suffix}"),
        )
    return {
        "org_id": org_id,
        "user_id": f"user-{suffix}",
        "role_id": f"role-{suffix}",
        "assessment_id": f"assessment-{suffix}",
        "version_id": f"version-{suffix}",
        "question_id": f"question-{suffix}",
        "session_id": f"session-{suffix}",
    }


def table_names(conn: sqlite3.Connection) -> set:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT"
        " LIKE 'sqlite_%'"
    ).fetchall()
    return {row["name"] for row in rows}


def test_foundation_tables_exist(connection):
    expected = {
        "organizations", "users", "roles", "memberships", "assessments",
        "assessment_versions", "questions", "sessions", "answers",
        "submissions", "reviews", "checks", "audit_events", "ai_artifacts",
    }
    assert expected <= table_names(connection)


def test_scoped_queries_return_only_own_tenant_rows(connection):
    seed_tenant(connection, ORG_A, "a")
    seed_tenant(connection, ORG_B, "b")

    sessions = connection.execute(
        "SELECT id FROM sessions WHERE organization_id = ? ORDER BY id",
        (ORG_A,),
    ).fetchall()
    assert [row["id"] for row in sessions] == ["session-a"]

    questions = connection.execute(
        "SELECT id FROM questions WHERE organization_id = ? ORDER BY id",
        (ORG_B,),
    ).fetchall()
    assert [row["id"] for row in questions] == ["question-b"]


def test_cross_tenant_answer_reference_is_rejected(connection):
    tenant_a = seed_tenant(connection, ORG_A, "a")
    tenant_b = seed_tenant(connection, ORG_B, "b")

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO answers (organization_id, id, session_id, question_id,"
            " answer_text, updated_at) VALUES (?, ?, ?, ?, 'text', '2026-01-01T00:00:00Z')",
            (tenant_a["org_id"], "answer-x", tenant_b["session_id"],
             tenant_a["question_id"]),
        )


def test_cross_tenant_question_reference_is_rejected(connection):
    tenant_a = seed_tenant(connection, ORG_A, "a")
    tenant_b = seed_tenant(connection, ORG_B, "b")

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO questions (organization_id, id, assessment_version_id,"
            " question_type, prompt, position, created_at)"
            " VALUES (?, ?, ?, 'text', 'Cross tenant.', 99,"
            " '2026-01-01T00:00:00Z')",
            (tenant_a["org_id"], "question-x", tenant_b["version_id"]),
        )


def test_membership_cannot_use_another_tenants_role(connection):
    seed_tenant(connection, ORG_A, "a")
    seed_tenant(connection, ORG_B, "b")

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO memberships (organization_id, id, user_id, role_id,"
            " created_at, updated_at)"
            " VALUES (?, ?, ?, ?, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')",
            (ORG_A, "member-x", "user-b", "role-b"),
        )


def test_up_down_up_replay_is_clean(connection):
    seed_tenant(connection, ORG_A, "a")

    migrate_down(connection)
    assert table_names(connection) == set()

    migrate_up(connection)
    assert "organizations" in table_names(connection)
    rows = connection.execute("SELECT COUNT(*) AS n FROM sessions").fetchone()
    assert rows["n"] == 0
