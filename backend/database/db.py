"""SQLite3 connection management and database initialization."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from config import Settings

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Create a configured SQLite3 connection with foreign keys enabled."""
    target = db_path or Settings.DATABASE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager handling transaction commit/rollback and closing."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _run_safe_migrations(conn: sqlite3.Connection) -> None:
    """Apply non-destructive additive migrations while preserving all existing data."""
    cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(uploaded_documents)").fetchall()
    }
    if cols and "raw_text" not in cols:
        conn.execute(
            "ALTER TABLE uploaded_documents ADD COLUMN raw_text TEXT NOT NULL DEFAULT ''"
        )


def init_db(db_path: Path | None = None) -> None:
    """Initialize SQLite schema and ensure default non-sensitive preferences exist."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        conn.executescript(schema_sql)
        _run_safe_migrations(conn)
        now = utc_now_iso()
        default_prefs = {
            "preferred_tone": "Professional",
            "currency": "INR",
            "groq_model": Settings.GROQ_MODEL,
            "hf_embedding_model": Settings.HF_EMBEDDING_MODEL,
        }
        for key, value in default_prefs.items():
            conn.execute(
                """
                INSERT OR IGNORE INTO user_preferences (key, value, updated_at)
                VALUES (?, ?, ?)
                """,
                (key, value, now),
            )


def log_activity(
    conn: sqlite3.Connection,
    business_id: int | None,
    module: str,
    action: str,
    description: str,
    is_ai_recommendation: bool = False,
) -> None:
    """Record an activity or AI recommendation event in SQLite."""
    conn.execute(
        """
        INSERT INTO activity_logs
            (business_id, module, action, description, is_ai_recommendation, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            business_id,
            module,
            action,
            description,
            1 if is_ai_recommendation else 0,
            utc_now_iso(),
        ),
    )
