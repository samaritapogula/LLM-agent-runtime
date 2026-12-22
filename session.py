# session.py

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).resolve().parent / "sessions.db"


def init_db() -> None:
    """
    Create the sessions table if it does not exist.

    Also handles migration from the old schema that did not contain
    the 'updated_at' column.
    """
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        # Check whether the table already exists
        row = conn.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type='table' AND name='sessions'
            """
        ).fetchone()

        if row is None:
            # Fresh database: create the latest schema
            conn.execute(
                """
                CREATE TABLE sessions (
                    session_id TEXT PRIMARY KEY,
                    messages   TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )
            return

        # Existing table: inspect columns
        columns = [
            r[1]
            for r in conn.execute("PRAGMA table_info(sessions)").fetchall()
        ]

        # Old schema missing updated_at -> migrate
        if "updated_at" not in columns:
            logger.warning(
                "Migrating sessions table to add 'updated_at' column."
            )

            conn.execute(
                """
                ALTER TABLE sessions
                ADD COLUMN updated_at TEXT
                """
            )

            conn.execute(
                """
                UPDATE sessions
                SET updated_at = datetime('now')
                WHERE updated_at IS NULL
                """
            )


def save_session(session_id: str, messages: list[dict]) -> None:
    """
    Save or update a session.
    """
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO sessions
                (session_id, messages, updated_at)
            VALUES
                (?, ?, datetime('now'))
            """,
            (session_id, json.dumps(messages)),
        )


def load_session(session_id: str) -> list[dict] | None:
    """
    Load a saved session.
    Returns None if the session does not exist.
    """
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        row = conn.execute(
            """
            SELECT messages
            FROM sessions
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()

    if row is None:
        return None

    try:
        return json.loads(row[0])
    except json.JSONDecodeError:
        logger.warning(
            "Session '%s' contains corrupt data and will be ignored.",
            session_id,
        )
        return None


def list_sessions() -> list[dict]:
    """
    Return all saved sessions sorted by most recently updated.
    """
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        rows = conn.execute(
            """
            SELECT session_id, updated_at
            FROM sessions
            ORDER BY updated_at DESC
            """
        ).fetchall()

    return [
        {
            "session_id": row[0],
            "updated_at": row[1],
        }
        for row in rows
    ]
