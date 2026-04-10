import json
import sqlite3
from pathlib import Path
from threading import Lock

DB_PATH = Path(__file__).resolve().parent / "reports.db"
_LOCK = Lock()


def clear_reports() -> None:
    with _LOCK:
        if DB_PATH.exists():
            DB_PATH.unlink()


def init_db() -> None:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                repo_url TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def create_report(repo_url: str, snapshot: dict, analysis: dict, created_at: str) -> dict:
    payload = {
        "repo_url": repo_url,
        "snapshot": snapshot,
        "analysis": analysis,
    }
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO reports (repo_url, payload_json, created_at)
            VALUES (?, ?, ?)
            """,
            (repo_url, json.dumps(payload), created_at),
        )
        conn.commit()
        report_id = cursor.lastrowid
    return {"id": report_id, "created_at": created_at, **payload}


def list_reports(limit: int = 20) -> list[dict]:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            """
            SELECT id, payload_json, created_at
            FROM reports
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    reports: list[dict] = []
    for row in rows:
        payload = json.loads(row[1])
        reports.append({"id": row[0], "created_at": row[2], **payload})
    return reports


def get_report(report_id: int) -> dict | None:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT payload_json, created_at
            FROM reports
            WHERE id = ?
            """,
            (report_id,),
        ).fetchone()
    if not row:
        return None
    payload = json.loads(row[0])
    return {"id": report_id, "created_at": row[1], **payload}

