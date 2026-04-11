import json
import os

import psycopg2


def _database_url() -> str:
    explicit = os.getenv("REPO_FETCHER_DATABASE_URL")
    if explicit:
        return explicit
    host = os.getenv("DB_HOST", "postgres")
    port = os.getenv("DB_PORT", "5432")
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "postgres")
    name = os.getenv("REPO_FETCHER_DB_NAME", "repo_fetcher")
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


def _connect():
    return psycopg2.connect(_database_url())


def init_db() -> None:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS repository_snapshots (
                    id BIGSERIAL PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_repository_snapshots_full_name_id
                ON repository_snapshots (full_name, id DESC)
                """
            )


def get_latest_snapshot(full_name: str) -> dict | None:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT payload_json
                FROM repository_snapshots
                WHERE full_name = %s
                ORDER BY id DESC
                LIMIT 1
                """,
                (full_name,),
            )
            row = cur.fetchone()
    if not row:
        return None
    return json.loads(row[0])


def save_snapshot(full_name: str, payload: dict, created_at: str) -> None:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO repository_snapshots (full_name, payload_json, created_at)
                VALUES (%s, %s, %s::timestamptz)
                """,
                (full_name, json.dumps(payload), created_at),
            )

