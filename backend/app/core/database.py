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
FOUNDATION_UP = _MIGRATIONS_DIR / "0001_cast_foundation.sql"
FOUNDATION_DOWN = _MIGRATIONS_DIR / "0001_cast_foundation.down.sql"
FOUNDATION_VERSION = "0001_cast_foundation"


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
    """Apply the foundation migration once and record its version."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.commit()
    applied = connection.execute(
        "SELECT 1 FROM schema_migrations WHERE version = ?",
        (FOUNDATION_VERSION,),
    ).fetchone()
    if applied is not None:
        return
    apply_sql_file(connection, FOUNDATION_UP)
    connection.execute(
        "INSERT INTO schema_migrations (version) VALUES (?)",
        (FOUNDATION_VERSION,),
    )
    connection.commit()


def migrate_down(connection: sqlite3.Connection) -> None:
    """Reverse the foundation migration and remove its version record."""
    apply_sql_file(connection, FOUNDATION_DOWN)
    connection.execute(
        "DELETE FROM schema_migrations WHERE version = ?",
        (FOUNDATION_VERSION,),
    )
    connection.commit()
