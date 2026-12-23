"""Provision isolated end-to-end auth fixtures (CAST-53, test-only).

Writes verified recruiter and candidate accounts plus workspace memberships
directly into the disposable Playwright SQLite database, using the real
registration and verification services with an in-memory mail capture. The
browser tests still sign in through the normal form; no fixture identity or
dev-token path is used anywhere in application code.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.auth import hash_token, isoformat, utc_now
from backend.app.core.database import development_connection, migrate_up
from backend.app.domains.auth.credentials.service import register, verify_email
from backend.app.domains.auth.recovery.service import request_recovery
from backend.app.domains.auth.schemas import RegisterRequest

ORG_ID = "org-cast-e2e"
EXPIRED_RESET_TOKEN = "e2e-expired-reset-token"


class CaptureMail:
    """In-memory mail capture for the isolated test database only."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    def send_verification(self, email: str, token: str) -> None:
        self.sent.append(("verification", email, token))

    def send_password_recovery(self, email: str, token: str) -> None:
        self.sent.append(("recovery", email, token))


def _register_verified(
    connection,
    mail: CaptureMail,
    *,
    email: str,
    display_name: str,
    password: str,
) -> str:
    existing = connection.execute(
        "SELECT id FROM users WHERE email = ?", (email,)
    ).fetchone()
    if existing is not None:
        return existing["id"]
    register(
        connection,
        RegisterRequest(email=email, display_name=display_name, password=password),
        mail,
    )
    verification = next(
        token for kind, target, token in reversed(mail.sent)
        if kind == "verification" and target == email
    )
    user_id = connection.execute(
        "SELECT id FROM users WHERE email = ?", (email,)
    ).fetchone()["id"]
    verify_email(connection, verification)
    return user_id


def _ensure_workspace(connection, recruiter_id: str, candidate_id: str) -> None:
    now = isoformat(utc_now())
    connection.execute(
        """
        INSERT OR IGNORE INTO organizations
            (id, name, slug, status, created_at, updated_at)
        VALUES (?, 'Cast E2E Workspace', 'cast-e2e', 'active', ?, ?)
        """,
        (ORG_ID, now, now),
    )
    roles = (
        ("role-recruiter", "recruiter", '["assessment.read", "assessment.write"]'),
        ("role-candidate", "candidate", '["assessment.read"]'),
    )
    for role_id, name, permissions in roles:
        connection.execute(
            """
            INSERT OR IGNORE INTO roles
                (organization_id, id, name, permissions, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ORG_ID, role_id, name, permissions, now, now),
        )
    memberships = (
        ("member-recruiter", recruiter_id, "role-recruiter"),
        ("member-candidate", candidate_id, "role-candidate"),
    )
    for membership_id, user_id, role_id in memberships:
        connection.execute(
            """
            INSERT OR IGNORE INTO memberships
                (organization_id, id, user_id, role_id, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'active', ?, ?)
            """,
            (ORG_ID, membership_id, user_id, role_id, now, now),
        )
    connection.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    arguments = parser.parse_args()

    connection = development_connection(arguments.database)
    migrate_up(connection)

    recruiter_password = "E2E-Recruiter-Pass1"
    candidate_password = "E2E-Candidate-Pass1"
    reset_password = "E2E-Reset-Pass1"
    reset_email = "reset@cast-e2e.test"

    mail = CaptureMail()
    recruiter_id = _register_verified(
        connection,
        mail,
        email="recruiter@cast-e2e.test",
        display_name="E2E Recruiter",
        password=recruiter_password,
    )
    candidate_id = _register_verified(
        connection,
        mail,
        email="candidate@cast-e2e.test",
        display_name="E2E Candidate",
        password=candidate_password,
    )
    reset_id = _register_verified(
        connection,
        mail,
        email=reset_email,
        display_name="E2E Reset User",
        password=reset_password,
    )
    _ensure_workspace(connection, recruiter_id, candidate_id)

    # Expired single-use recovery token for the candidate account.
    connection.execute(
        """
        INSERT INTO auth_password_resets
            (id, user_id, token_hash, expires_at, consumed_at, created_at)
        VALUES (?, ?, ?, ?, NULL, ?)
        """,
        (
            str(uuid4()),
            candidate_id,
            hash_token(EXPIRED_RESET_TOKEN),
            isoformat(utc_now() - timedelta(hours=1)),
            isoformat(utc_now()),
        ),
    )

    # One live recovery token for the dedicated reset account.
    recovery_mail = CaptureMail()
    request_recovery(connection, reset_email, recovery_mail)
    valid_reset_token = recovery_mail.sent[-1][2]
    connection.commit()
    connection.close()

    print(
        json.dumps(
            {
                "recruiter": {
                    "email": "recruiter@cast-e2e.test",
                    "password": recruiter_password,
                },
                "candidate": {
                    "email": "candidate@cast-e2e.test",
                    "password": candidate_password,
                },
                "reset": {
                    "email": reset_email,
                    "password": reset_password,
                    "validToken": valid_reset_token,
                    "expiredToken": EXPIRED_RESET_TOKEN,
                },
            }
        )
    )


if __name__ == "__main__":
    main()
