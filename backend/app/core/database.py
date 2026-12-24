"""Interview OS storage boundary (CAST-23).

Development storage adapter and controlled migration entry points. SQLite
keeps local development and tests dependency-free; the same portable
migration files apply to a disposable PostgreSQL database (staging
verification before production enablement, see docs/api/storage.md).
Production PostgreSQL wiring is deferred to a later approved ticket; this
module refuses to serve production storage.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Union

from backend.app.core.config import Settings

_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations" / "postgres"
MIGRATIONS = (
    (
        "0001_cast_foundation",
        _MIGRATIONS_DIR / "0001_cast_foundation.sql",
        _MIGRATIONS_DIR / "0001_cast_foundation.down.sql",
    ),
    (
        "0002_cast_auth",
        _MIGRATIONS_DIR / "0002_cast_auth.sql",
        _MIGRATIONS_DIR / "0002_cast_auth.down.sql",
    ),
    (
        "0003_cast_54_authoring_drafts",
        _MIGRATIONS_DIR / "0003_cast_54_authoring_drafts.sql",
        _MIGRATIONS_DIR / "0003_cast_54_authoring_drafts.down.sql",
    ),
    (
        "0004_cast_40_assessment_releases",
        _MIGRATIONS_DIR / "0004_cast_40_assessment_releases.sql",
        _MIGRATIONS_DIR / "0004_cast_40_assessment_releases.down.sql",
    ),
    (
        "0005_cast_29_assessment_invitations",
        _MIGRATIONS_DIR / "0005_cast_29_assessment_invitations.sql",
        _MIGRATIONS_DIR / "0005_cast_29_assessment_invitations.down.sql",
    ),
    (
        "0006_cast_25_candidate_readiness",
        _MIGRATIONS_DIR / "0006_cast_25_candidate_readiness.sql",
        _MIGRATIONS_DIR / "0006_cast_25_candidate_readiness.down.sql",
    ),
    (
        "0007_cast_26_question_drafts",
        _MIGRATIONS_DIR / "0007_cast_26_question_drafts.sql",
        _MIGRATIONS_DIR / "0007_cast_26_question_drafts.down.sql",
    ),
)


def configured_database_path() -> str:
    """Return the configured development database, defaulting to memory."""
    return os.environ.get("DATABASE_PATH") or ":memory:"


def development_connection(
    database: Union[str, Path, None] = None,
) -> sqlite3.Connection:
    """Open a development SQLite connection with tenant-safety defaults."""
    if Settings.from_environ().is_production:
        raise RuntimeError("SQLite development storage is not allowed in production")
    resolved_database = (
        configured_database_path() if database is None else database
    )
    connection = sqlite3.connect(str(resolved_database))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def transaction(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Explicit transaction boundary: commit on success, rollback on error."""
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise


def apply_sql_file(connection: sqlite3.Connection, script_path: Path) -> None:
    connection.executescript(script_path.read_text(encoding="utf-8"))
    connection.commit()


def migrate_up(connection: sqlite3.Connection) -> None:
    """Apply every pending migration once and record its ledger version."""
    _ensure_migration_ledger(connection)
    for version, up_path, _ in MIGRATIONS:
        applied = connection.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            (version,),
        ).fetchone()
        if applied is not None:
            continue
        apply_sql_file(connection, up_path)
        connection.execute(
            "INSERT INTO schema_migrations (version) VALUES (?)",
            (version,),
        )
        connection.commit()


def migrate_down(connection: sqlite3.Connection) -> None:
    """Reverse applied migrations in reverse order and clear the ledger."""
    _ensure_migration_ledger(connection)
    for version, _, down_path in reversed(MIGRATIONS):
        applied = connection.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            (version,),
        ).fetchone()
        if applied is None:
            continue
        apply_sql_file(connection, down_path)
        connection.execute(
            "DELETE FROM schema_migrations WHERE version = ?",
            (version,),
        )
        connection.commit()
    connection.execute("DROP TABLE IF EXISTS schema_migrations")
    connection.commit()


def _ensure_migration_ledger(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.commit()
