import json
import os

import psycopg2


def _database_url() -> str:
    explicit = os.getenv("ANALYZER_DATABASE_URL")
    if explicit:
        return explicit
    host = os.getenv("DB_HOST", "postgres")
    port = os.getenv("DB_PORT", "5432")
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "postgres")
    name = os.getenv("ANALYZER_DB_NAME", "analyzer")
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


def _connect():
    return psycopg2.connect(_database_url())


def init_db() -> None:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS analysis_runs (
                    id BIGSERIAL PRIMARY KEY,
                    repo_url TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL
                )
                """
            )


def save_run(repo_url: str, provider: str, result: dict, created_at: str) -> dict:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO analysis_runs (repo_url, provider, result_json, created_at)
                VALUES (%s, %s, %s, %s::timestamptz)
                RETURNING id
                """,
                (repo_url, provider, json.dumps(result), created_at),
            )
            run_id = cur.fetchone()[0]
    return {"id": run_id, "repo_url": repo_url, "provider": provider, "created_at": created_at, **result}


def list_runs(limit: int = 20) -> list[dict]:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, repo_url, provider, result_json, created_at
                FROM analysis_runs
                ORDER BY id DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = cur.fetchall()
    runs: list[dict] = []
    for row in rows:
        payload = json.loads(row[3])
        runs.append({"id": row[0], "repo_url": row[1], "provider": row[2], "created_at": row[4], **payload})
    return runs

