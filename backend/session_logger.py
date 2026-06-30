"""
session_logger.py
=================

Optional, fully-local SQLite logging of completed reading sessions.

A "session" is one continuous measurement run (from when the user starts the
camera to when they stop). We store summary statistics only — no video, no
images, nothing leaves the machine.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "pulsecv.db"


@dataclass
class Session:
    id: int | None
    timestamp: str
    avg_bpm: float
    min_bpm: float
    max_bpm: float
    duration_seconds: float
    signal_quality_avg: float


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the sessions table if it doesn't exist yet."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id                 INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp          TEXT    NOT NULL,
                avg_bpm            REAL    NOT NULL,
                min_bpm            REAL    NOT NULL,
                max_bpm            REAL    NOT NULL,
                duration_seconds   REAL    NOT NULL,
                signal_quality_avg REAL    NOT NULL
            )
            """
        )
        conn.commit()


def save_session(
    avg_bpm: float,
    min_bpm: float,
    max_bpm: float,
    duration_seconds: float,
    signal_quality_avg: float,
    timestamp: str | None = None,
) -> Session:
    """Persist a completed session and return it (with its new id)."""
    ts = timestamp or datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO sessions
                (timestamp, avg_bpm, min_bpm, max_bpm, duration_seconds, signal_quality_avg)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ts, avg_bpm, min_bpm, max_bpm, duration_seconds, signal_quality_avg),
        )
        conn.commit()
        new_id = cur.lastrowid
    return Session(new_id, ts, avg_bpm, min_bpm, max_bpm, duration_seconds, signal_quality_avg)


def get_sessions(limit: int = 100) -> list[Session]:
    """Return recent sessions, newest first."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM sessions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [
        Session(
            id=row["id"],
            timestamp=row["timestamp"],
            avg_bpm=row["avg_bpm"],
            min_bpm=row["min_bpm"],
            max_bpm=row["max_bpm"],
            duration_seconds=row["duration_seconds"],
            signal_quality_avg=row["signal_quality_avg"],
        )
        for row in rows
    ]
