from __future__ import annotations

import json
import sqlite3
from pathlib import Path

DB_PATH = Path("sessions.db")


def init_db() -> None:
    """
    Create the sessions table if it does not exist.
    """
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                messages TEXT NOT NULL
            )
            """
        )


def save_session(session_id: str, messages: list[dict]) -> None:
    """
    Save conversation history to SQLite.
    """
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO sessions (session_id, messages)
            VALUES (?, ?)
            """,
            (session_id, json.dumps(messages)),
        )


def load_session(session_id: str) -> list[dict] | None:
    """
    Load conversation history from SQLite.
    Returns None if the session does not exist.
    """
    with sqlite3.connect(DB_PATH) as conn:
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

    return json.loads(row[0])
