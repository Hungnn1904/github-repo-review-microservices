"""
Smart caching layer to reduce API calls to Gemini.
Cache AI results by repo_full_name + snapshot hash.
"""

import hashlib
import json
import os
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

DB_PATH = Path("/tmp/analyzer_cache.db")
CACHE_SCHEMA_VERSION = "v3"


def _init_cache_db() -> None:
    """Initialize cache database."""
    if not DB_PATH.exists():
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_cache (
                repo_full_name TEXT,
                snapshot_hash TEXT,
                analysis_result TEXT,
                cached_at TEXT,
                PRIMARY KEY (repo_full_name, snapshot_hash)
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX idx_cached_at ON ai_cache(cached_at)
            """
        )
        conn.commit()
        conn.close()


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

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute(
        "SELECT analysis_result, cached_at FROM ai_cache WHERE repo_full_name = ? AND snapshot_hash = ?",
        (repo_full_name, snap_hash),
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    result_json, cached_at_str = row
    cached_at = datetime.fromisoformat(cached_at_str)

    # Check age
    if (datetime.now(UTC) - cached_at.replace(tzinfo=UTC)).days > cache_days:
        return None  # Cache expired

    return json.loads(result_json)


def cache_analysis(
    repo_full_name: str, snapshot: dict[str, Any], analysis: dict[str, Any]
) -> None:
    """Store AI analysis result in cache."""
    _init_cache_db()
    snap_hash = _snapshot_hash(snapshot)

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        INSERT OR REPLACE INTO ai_cache (repo_full_name, snapshot_hash, analysis_result, cached_at)
        VALUES (?, ?, ?, ?)
        """,
        (repo_full_name, snap_hash, json.dumps(analysis), datetime.now(UTC).isoformat()),
    )
    conn.commit()
    conn.close()


def clear_old_cache(days: int = 30) -> int:
    """Remove cache entries older than N days. Return count deleted."""
    _init_cache_db()
    older_than = (datetime.now(UTC) - timedelta(days=days)).isoformat()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute("DELETE FROM ai_cache WHERE cached_at < ?", (older_than,))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()

    return deleted


def clear_cache() -> None:
    """Remove the entire cache file so every service startup begins clean."""
    if DB_PATH.exists():
        DB_PATH.unlink()
