import json
import sqlite3
from pathlib import Path
from threading import Lock

DB_PATH = Path(__file__).resolve().parent / "analysis_runs.db"
_LOCK = Lock()


def init_db() -> None:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                repo_url TEXT NOT NULL,
                provider TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_run(repo_url: str, provider: str, result: dict, created_at: str) -> dict:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO analysis_runs (repo_url, provider, result_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (repo_url, provider, json.dumps(result), created_at),
        )
        conn.commit()
        run_id = cursor.lastrowid
    return {"id": run_id, "repo_url": repo_url, "provider": provider, "created_at": created_at, **result}


def list_runs(limit: int = 20) -> list[dict]:
    with _LOCK, sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            """
            SELECT id, repo_url, provider, result_json, created_at
            FROM analysis_runs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    runs: list[dict] = []
    for row in rows:
        payload = json.loads(row[3])
        runs.append({"id": row[0], "repo_url": row[1], "provider": row[2], "created_at": row[4], **payload})
    return runs

