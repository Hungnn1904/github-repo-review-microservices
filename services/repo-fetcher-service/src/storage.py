import json
import sqlite3
from pathlib import Path
from threading import Lock

DB_PATH = Path(__file__).resolve().parent / "repo_cache.db"
_LOCK = Lock()


def init_db() -> None:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS repository_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def get_latest_snapshot(full_name: str) -> dict | None:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT payload_json
            FROM repository_snapshots
            WHERE full_name = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (full_name,),
        ).fetchone()
    if not row:
        return None
    return json.loads(row[0])


def save_snapshot(full_name: str, payload: dict, created_at: str) -> None:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO repository_snapshots (full_name, payload_json, created_at)
            VALUES (?, ?, ?)
            """,
            (full_name, json.dumps(payload), created_at),
        )
        conn.commit()

