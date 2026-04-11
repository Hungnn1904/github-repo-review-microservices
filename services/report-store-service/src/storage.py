import json
import os

import psycopg2


def _database_url() -> str:
    explicit = os.getenv("REPORT_STORE_DATABASE_URL")
    if explicit:
        return explicit
    host = os.getenv("DB_HOST", "postgres")
    port = os.getenv("DB_PORT", "5432")
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "postgres")
    name = os.getenv("REPORT_STORE_DB_NAME", "report_store")
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


def _connect():
    return psycopg2.connect(_database_url())


def clear_reports() -> None:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE reports RESTART IDENTITY")


def init_db() -> None:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS reports (
                    id BIGSERIAL PRIMARY KEY,
                    repo_url TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL
                )
                """
            )


def create_report(repo_url: str, snapshot: dict, analysis: dict, created_at: str) -> dict:
    payload = {
        "repo_url": repo_url,
        "snapshot": snapshot,
        "analysis": analysis,
    }
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO reports (repo_url, payload_json, created_at)
                VALUES (%s, %s, %s::timestamptz)
                RETURNING id
                """,
                (repo_url, json.dumps(payload), created_at),
            )
            report_id = cur.fetchone()[0]
    return {"id": report_id, "created_at": created_at, **payload}


def list_reports(limit: int = 20) -> list[dict]:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, payload_json, created_at
                FROM reports
                ORDER BY id DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = cur.fetchall()
    reports: list[dict] = []
    for row in rows:
        payload = json.loads(row[1])
        reports.append({"id": row[0], "created_at": row[2], **payload})
    return reports


def get_report(report_id: int) -> dict | None:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT payload_json, created_at
                FROM reports
                WHERE id = %s
                """,
                (report_id,),
            )
            row = cur.fetchone()
    if not row:
        return None
    payload = json.loads(row[0])
    return {"id": report_id, "created_at": row[1], **payload}

