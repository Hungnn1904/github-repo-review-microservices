"""
Smart caching layer to reduce API calls to Gemini.
Cache AI results by repo_full_name + snapshot hash.
"""

import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg2


def _cache_database_url() -> str:
    explicit = os.getenv("ANALYZER_CACHE_DATABASE_URL")
    if explicit:
        return explicit
    host = os.getenv("DB_HOST", "postgres")
    port = os.getenv("DB_PORT", "5432")
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "postgres")
    name = os.getenv("ANALYZER_CACHE_DB_NAME", os.getenv("ANALYZER_DB_NAME", "analyzer"))
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


CACHE_SCHEMA_VERSION = "v3"


def _connect():
    return psycopg2.connect(_cache_database_url())


def _init_cache_db() -> None:
    """Initialize cache database."""
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_cache (
                    repo_full_name TEXT,
                    snapshot_hash TEXT,
                    analysis_result TEXT,
                    cached_at TIMESTAMPTZ,
                    PRIMARY KEY (repo_full_name, snapshot_hash)
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_ai_cache_cached_at ON ai_cache(cached_at)
                """
            )


def _snapshot_hash(snapshot: dict[str, Any]) -> str:
    """Generate deterministic hash of snapshot."""
    # Use critical fields only (not timestamps)
    key_fields = {
        "cache_schema_version": CACHE_SCHEMA_VERSION,
        "repo": snapshot.get("repo", {}),
        "documentation": snapshot.get("documentation", {}),
        "structure": snapshot.get("structure", {}),
        "activity": snapshot.get("activity", {}),
        "languages": snapshot.get("languages", {}),
    }
    data_str = json.dumps(key_fields, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(data_str.encode()).hexdigest()[:16]


def get_cached_analysis(
    repo_full_name: str, snapshot: dict[str, Any], max_age_days: int = 7
) -> dict[str, Any] | None:
    """
    Retrieve cached AI analysis for repo if exists and recent.
    max_age_days: invalidate cache if older than this.
    """
    _init_cache_db()
    cache_days = int(os.getenv("CACHE_MAX_AGE_DAYS", str(max_age_days)) or max_age_days)
    snap_hash = _snapshot_hash(snapshot)

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT analysis_result, cached_at FROM ai_cache WHERE repo_full_name = %s AND snapshot_hash = %s",
                (repo_full_name, snap_hash),
            )
            row = cur.fetchone()

    if not row:
        return None

    result_json, cached_at_raw = row
    cached_at = cached_at_raw if isinstance(cached_at_raw, datetime) else datetime.fromisoformat(cached_at_raw)
    if cached_at.tzinfo is None:
        cached_at = cached_at.replace(tzinfo=UTC)

    # Check age
    if (datetime.now(UTC) - cached_at.astimezone(UTC)).days > cache_days:
        return None  # Cache expired

    return json.loads(result_json)


def cache_analysis(
    repo_full_name: str, snapshot: dict[str, Any], analysis: dict[str, Any]
) -> None:
    """Store AI analysis result in cache."""
    _init_cache_db()
    snap_hash = _snapshot_hash(snapshot)

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ai_cache (repo_full_name, snapshot_hash, analysis_result, cached_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (repo_full_name, snapshot_hash)
                DO UPDATE SET analysis_result = EXCLUDED.analysis_result, cached_at = EXCLUDED.cached_at
                """,
                (repo_full_name, snap_hash, json.dumps(analysis), datetime.now(UTC).isoformat()),
            )


def clear_old_cache(days: int = 30) -> int:
    """Remove cache entries older than N days. Return count deleted."""
    _init_cache_db()
    older_than = (datetime.now(UTC) - timedelta(days=days)).isoformat()

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM ai_cache WHERE cached_at < %s::timestamptz", (older_than,))
            deleted = cur.rowcount

    return deleted


def clear_cache() -> None:
    """Clear cached rows from PostgreSQL-backed cache table."""
    _init_cache_db()
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE ai_cache")
