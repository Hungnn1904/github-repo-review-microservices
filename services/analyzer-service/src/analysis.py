from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from datetime import UTC, datetime
from typing import Any

import httpx

from advanced_prompting import build_advanced_prompt, compress_snapshot
from cache import cache_analysis, get_cached_analysis


RUBRIC_VERSION = "v2.2"
logger = logging.getLogger(__name__)
ANALYSIS_METRICS = {
    "total": 0,
    "cache_hit": 0,
    "heuristic": 0,
    "openrouter": 0,
    "gemini": 0,
}
SCORING_WEIGHTS = {
    "documentation": 0.25,
    "engineering": 0.35,
    "activity": 0.20,
    "maintainability": 0.20,
}


def _weighted_overall_score(breakdown: dict[str, int]) -> int:
    weighted_total = sum(
        breakdown[key] * SCORING_WEIGHTS[key]
        for key in ("documentation", "engineering", "activity", "maintainability")
    )
    return _bounded(round(weighted_total))


def _score_band(value: int) -> str:
    if value >= 85:
        return "excellent"
    if value >= 70:
        return "strong"
    if value >= 50:
        return "moderate"
    return "weak"


def _extract_json(text: str) -> dict[str, Any] | None:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _bounded(value: int, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, int(value)))


def _merge_unique_strings(base_items: list[Any] | Any, extra_items: list[Any] | Any, limit: int) -> list[str]:
    merged: list[str] = []
    for collection in (base_items, extra_items):
        if not isinstance(collection, list):
            continue
        for item in collection:
            text = str(item).strip()
            if text and text not in merged:
                merged.append(text)
            if len(merged) >= limit:
                return merged[:limit]
    return merged[:limit]


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        normalized = value.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)
    except ValueError:
        return None


def _keyword_score(text: str, keywords: list[str], per_keyword_points: int, maximum: int) -> int:
    lowered = text.lower()
    hits = sum(1 for keyword in keywords if keyword in lowered)
    return min(maximum, hits * per_keyword_points)


def _freshness_score(latest_commit_date: str | None) -> int:
    parsed = _parse_iso_datetime(latest_commit_date)
    if not parsed:
        return 0
    age_days = (datetime.now(UTC) - parsed).days
    if age_days <= 30:
        return 20
    if age_days <= 90:
        return 16
    if age_days <= 180:
        return 12
    if age_days <= 365:
        return 6
    return 0


def _merge_ai_insights(base_analysis: dict[str, Any], ai_data: dict[str, Any], provider: str, provider_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    analysis = dict(base_analysis)
    analysis["generated_by"] = provider
    analysis["summary"] = str(ai_data.get("summary") or analysis.get("summary") or "AI analysis completed.")
    analysis["strengths"] = _merge_unique_strings(analysis.get("strengths", []), ai_data.get("strengths", []), 8)
    analysis["risks"] = _merge_unique_strings(analysis.get("risks", []), ai_data.get("risks", []), 8)
    analysis["recommendations"] = _merge_unique_strings(analysis.get("recommendations", []), ai_data.get("recommendations", []), 10)
    notes = _merge_unique_strings([], ai_data.get("notes", []), 5)
    if notes:
        analysis["ai_notes"] = notes
    if provider_meta:
        analysis.update(provider_meta)
    return analysis


def _path_flags(paths: list[str]) -> dict[str, bool]:
    normalized = [path.lower() for path in paths]
    has_license = any(path.endswith("license") or path.endswith("license.md") for path in normalized)
    has_contributing = any("contributing" in path for path in normalized)
    has_changelog = any("changelog" in path or "changes" in path for path in normalized)
    has_security_policy = any("security" in path and path.endswith(".md") for path in normalized)

    manifest_markers = (
        "package.json",
        "requirements.txt",
        "pyproject.toml",
        "pipfile",
        "poetry.lock",
        "go.mod",
        "cargo.toml",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "composer.json",
        "gemfile",
        "mix.exs",
        "csproj",
        "global.json",
    )
    has_dependency_manifest = any(path.endswith(manifest_markers) for path in normalized)
    has_src_dir = any(path.startswith("src/") or path == "src" for path in normalized)

    # New criteria for v2.2
    has_readme = any("readme" in path for path in normalized)
    has_gitignore = any(path.endswith(".gitignore") for path in normalized)
    has_dockerfile = any(path.endswith("dockerfile") or "docker" in path for path in normalized)
    has_linter_config = any(
        path.endswith((".eslintrc", ".flake8", ".pylintrc", "pyproject.toml", "setup.cfg"))
        for path in normalized
    )
    has_github_workflows = any(".github" in path and "workflows" in path for path in normalized)

    return {
        "has_license": has_license,
        "has_contributing": has_contributing,
        "has_changelog": has_changelog,
        "has_security_policy": has_security_policy,
        "has_dependency_manifest": has_dependency_manifest,
        "has_src_dir": has_src_dir,
        "has_readme": has_readme,
        "has_gitignore": has_gitignore,
        "has_dockerfile": has_dockerfile,
        "has_linter_config": has_linter_config,
        "has_github_workflows": has_github_workflows,
    }


def _heuristic_analysis(snapshot: dict[str, Any]) -> dict[str, Any]:
    repo = snapshot.get("repo", {})
    docs = snapshot.get("documentation", {})
    structure = snapshot.get("structure", {})
    activity = snapshot.get("activity", {})
    metadata = snapshot.get("metadata", {})

    sample_paths = structure.get("sample_paths", []) or []
    flags = _path_flags(sample_paths)
    tree_warning = metadata.get("tree_warning")

    readme_length = int(docs.get("readme_length", 0) or 0)
    readme_excerpt = str(docs.get("readme_excerpt", "") or "")
    readme_sections_score = int(docs.get("readme_sections_score", 0) or 0)
    commit_count = int(activity.get("commit_count_90d", 0) or 0)
    contributor_count = int(activity.get("contributor_count", 0) or 0)
    open_prs = int(activity.get("open_pull_requests", 0) or 0)
    pr_merge_rate = float(activity.get("pr_merge_rate", 0) or 0)
    stale_open_pr_ratio = float(activity.get("stale_open_pr_ratio", 0) or 0)
    avg_pr_merge_hours = float(activity.get("avg_pr_merge_hours", 0) or 0)
    commit_consistency = float(activity.get("commit_consistency", 0) or 0)
    contributor_retention = float(activity.get("contributor_retention", 0) or 0)
    open_issues = int(repo.get("open_issues", 0) or 0)
    closed_issues = int(repo.get("closed_issues", 0) or 0)
    issue_resolution_rate = float(repo.get("issue_resolution_rate", 0) or 0)
    bug_label_ratio = float(repo.get("bug_label_ratio", 0) or 0)
    stale_open_issue_ratio = float(repo.get("stale_open_issue_ratio", 0) or 0)
    release_count = int(repo.get("release_count", 0) or 0)
    watchers = int(repo.get("watchers", 0) or 0)
    forks = int(repo.get("forks", 0) or 0)
    is_fork = bool(repo.get("is_fork", False))
    latest_commit_date = activity.get("latest_commit_date")
    recent_commit_authors = activity.get("recent_commit_authors", []) or []

    docs_score = 0
    docs_score += 24 if docs.get("readme_present") else 0
    docs_score += 14 if readme_length >= 1200 else 10 if readme_length >= 700 else 7 if readme_length >= 250 else 3 if readme_length > 0 else 0
    docs_score += min(25, readme_sections_score * 5)
    docs_score += _keyword_score(readme_excerpt, ["setup", "install", "usage", "contributing", "docker", "architecture"], 2, 10)
    docs_score += 12 if flags["has_license"] else 0
    docs_score += 8 if flags["has_contributing"] else 0
    docs_score += 4 if flags["has_changelog"] else 0
    docs_score += 3 if flags["has_security_policy"] else 0

    engineering_score = 0
    engineering_score += 18 if structure.get("has_tests") else 0
    engineering_score += 18 if structure.get("has_ci") else 0
    engineering_score += 12 if flags["has_dependency_manifest"] else 0
    engineering_score += 10 if flags["has_src_dir"] else 0
    engineering_score += 10 if flags["has_linter_config"] else 0
    engineering_score += 8 if flags["has_github_workflows"] else 0
    engineering_score += 16 if pr_merge_rate >= 0.85 else 12 if pr_merge_rate >= 0.65 else 8 if pr_merge_rate >= 0.45 else 3 if pr_merge_rate > 0 else 0
    engineering_score += 8 if avg_pr_merge_hours <= 48 and avg_pr_merge_hours > 0 else 5 if avg_pr_merge_hours <= 168 and avg_pr_merge_hours > 0 else 2 if avg_pr_merge_hours > 0 else 0

    activity_score = 0
    activity_score += 18 if commit_count >= 80 else 14 if commit_count >= 30 else 10 if commit_count >= 10 else 4 if commit_count > 0 else 0
    activity_score += 14 if contributor_count >= 6 else 10 if contributor_count >= 3 else 7 if contributor_count >= 2 else 3 if contributor_count >= 1 else 0
    activity_score += 12 if commit_consistency >= 0.75 else 9 if commit_consistency >= 0.55 else 6 if commit_consistency >= 0.35 else 3 if commit_consistency > 0 else 0
    activity_score += 10 if contributor_retention >= 0.6 else 7 if contributor_retention >= 0.4 else 4 if contributor_retention >= 0.2 else 2 if contributor_retention > 0 else 0
    activity_score += _freshness_score(latest_commit_date)
    activity_score += 8 if stale_open_pr_ratio <= 0.2 else 5 if stale_open_pr_ratio <= 0.4 else 2
    activity_score += 8 if open_prs <= 5 else 6 if open_prs <= 10 else 4 if open_prs <= 20 else 1 if open_prs <= 40 else 0
    activity_score += 8 if watchers >= 100 else 6 if watchers >= 25 else 4 if watchers >= 5 else 0
    activity_score += 4 if forks >= 10 else 3 if forks >= 3 else 1 if forks >= 1 else 0
    if is_fork:
        activity_score = max(0, activity_score - 5)

    maintainability_score = 0
    maintainability_score += 28 if issue_resolution_rate >= 0.8 else 22 if issue_resolution_rate >= 0.65 else 16 if issue_resolution_rate >= 0.45 else 9 if closed_issues > 0 else 0
    maintainability_score += 18 if open_issues <= 20 else 13 if open_issues <= 80 else 9 if open_issues <= 200 else 4
    maintainability_score += 12 if stale_open_pr_ratio <= 0.2 else 8 if stale_open_pr_ratio <= 0.4 else 4
    maintainability_score += 12 if stale_open_issue_ratio <= 0.2 else 8 if stale_open_issue_ratio <= 0.4 else 4
    maintainability_score += 10 if bug_label_ratio <= 0.25 else 7 if bug_label_ratio <= 0.45 else 4 if bug_label_ratio > 0 else 6
    maintainability_score += 10 if flags["has_security_policy"] else 3
    maintainability_score += 6 if docs.get("readme_present") and flags["has_license"] else 3 if docs.get("readme_present") or flags["has_license"] else 0
    maintainability_score += 4 if release_count > 0 else 0
    if tree_warning:
        maintainability_score = max(0, maintainability_score - 3)

    breakdown = {
        "documentation": _bounded(docs_score),
        "engineering": _bounded(engineering_score),
        "activity": _bounded(activity_score),
        "maintainability": _bounded(maintainability_score),
    }

    quality_score = _weighted_overall_score(breakdown)

    strengths: list[str] = []
    if docs.get("readme_present"):
        strengths.append("Repository provides onboarding documentation via README.")
    if readme_excerpt:
        strengths.append("README includes enough text for keyword-based onboarding signal extraction.")
    if flags["has_license"]:
        strengths.append("A license file is present, improving reuse and compliance clarity.")
    if structure.get("has_dockerfile"):
        strengths.append("Container definition is available for reproducible execution.")
    if structure.get("has_ci"):
        strengths.append("Automated CI workflow is present for quality gates.")
    if structure.get("has_tests"):
        strengths.append("Test-related directories or files were detected.")
    if flags["has_linter_config"]:
        strengths.append("Code quality tools (linter/formatter) are configured for consistency.")
    if flags["has_github_workflows"]:
        strengths.append("GitHub Actions workflows automate testing, linting, and deployment.")
    if pr_merge_rate >= 0.65:
        strengths.append("Pull request merge rate indicates healthy review throughput.")
    if commit_consistency >= 0.55:
        strengths.append("Commit activity is distributed consistently across recent weeks.")
    if contributor_retention >= 0.4:
        strengths.append("A meaningful share of contributors return for multiple commits.")
    if release_count > 0:
        strengths.append("Releases are published, which improves versioning and maintainability.")
    if commit_count > 10:
        strengths.append("The repository shows ongoing activity in the last 90 days.")

    risks: list[str] = []
    if not docs.get("readme_present") or readme_length < 250:
        risks.append("Documentation coverage appears limited for onboarding and maintenance.")
    if not flags["has_license"]:
        risks.append("Missing license file may limit external adoption and contribution confidence.")
    if not structure.get("has_ci"):
        risks.append("No CI workflow detected; regressions may be caught late.")
    if not structure.get("has_tests"):
        risks.append("Automated tests are not clearly discoverable.")
    if not flags["has_linter_config"]:
        risks.append("No code quality tooling (linter/formatter) found; style inconsistencies may accumulate.")
    if pr_merge_rate > 0 and pr_merge_rate < 0.45:
        risks.append("Low PR merge rate may indicate bottlenecks in review and integration flow.")
    if stale_open_pr_ratio > 0.4:
        risks.append("A high ratio of stale open pull requests suggests delayed integration.")
    if stale_open_issue_ratio > 0.4:
        risks.append("Many open issues remain stale beyond 30 days, indicating maintenance pressure.")
    if bug_label_ratio > 0.45:
        risks.append("A high bug-label ratio indicates potential quality debt.")
    if open_prs > 20:
        risks.append("Open pull request volume may indicate review bottlenecks.")
    if open_issues > 300:
        risks.append("Large open issue backlog suggests triage debt.")
    if not flags["has_gitignore"]:
        risks.append("No .gitignore file; unintended artifacts may be tracked.")
    if is_fork:
        risks.append("Repository is a fork, so originality and maintenance signals may be weaker.")
    if latest_commit_date and _freshness_score(latest_commit_date) == 0:
        risks.append("No recent commit activity detected; the repository may be stale.")
    if tree_warning:
        risks.append(f"Repository tree inspection was incomplete: {tree_warning}.")

    recommendations: list[str] = []
    if not structure.get("has_ci"):
        recommendations.append("Add CI checks for linting, unit tests, and basic security scanning.")
    if not structure.get("has_tests"):
        recommendations.append("Introduce smoke tests and at least one critical-path test suite.")
    if pr_merge_rate < 0.45:
        recommendations.append("Review PR workflow and approval policy to improve merge throughput.")
    if stale_open_pr_ratio > 0.4:
        recommendations.append("Set PR review SLA and auto-stale policy to reduce long-open pull requests.")
    if stale_open_issue_ratio > 0.4:
        recommendations.append("Add weekly issue triage and stale issue cleanup routine.")
    if not flags["has_linter_config"]:
        recommendations.append("Set up a linter/formatter (eslint, flake8, prettier) for code consistency.")
    if not flags["has_github_workflows"]:
        recommendations.append("Configure GitHub Actions to automate testing and quality checks.")
    if readme_length < 700:
        recommendations.append("Expand README with setup, architecture, and contribution workflow guidance.")
    if not flags["has_license"]:
        recommendations.append("Add a LICENSE file and reference it in documentation.")
    if not flags["has_security_policy"]:
        recommendations.append("Publish a SECURITY.md policy for vulnerability reporting.")
    if is_fork:
        recommendations.append("Document which upstream changes are tracked and how fork-specific maintenance is handled.")
    if tree_warning:
        recommendations.append("Fix repository tree access so deeper structure signals are available for scoring.")
    recommendations.append("Track issue/PR aging metrics weekly to control maintenance backlog.")

    return {
        "generated_by": "heuristic",
        "overall_score": _bounded(quality_score),
        "score_band": _score_band(quality_score),
        "summary": f"{repo.get('full_name', 'Repository')} appears {_score_band(quality_score)} with weighted performance across documentation, engineering quality, activity, and maintainability.",
        "strengths": strengths,
        "risks": risks,
        "recommendations": recommendations,
        "breakdown": breakdown,
        "rubric_version": RUBRIC_VERSION,
        "scoring_weights": SCORING_WEIGHTS,
        "scoring_explain": [
            "Weighted language-agnostic rubric uses four categories.",
            "Heuristic signals include README keywords, commit freshness, contributor diversity, watchers, forks, releases, and issue resolution rate.",
            "Heuristic mode is deterministic and used when AI is unavailable or for the score baseline.",
        ],
    }


async def _openrouter_analysis(snapshot: dict[str, Any], heuristic_analysis: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return None, "openrouter_no_api_key"

    model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash")
    compressed_snapshot = compress_snapshot(snapshot)
    prompt = build_advanced_prompt(compressed_snapshot, heuristic_analysis, provider_name="OpenRouter")

    timeout_seconds = float(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "60"))
    transient_retries = int(os.getenv("OPENROUTER_TRANSIENT_RETRIES", "2"))
    retry_backoff_seconds = float(os.getenv("OPENROUTER_RETRY_BACKOFF_SECONDS", "1.0"))

    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 600,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        body: dict[str, Any] | None = None
        for attempt in range(transient_retries + 1):
            try:
                response = await client.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload)
                response.raise_for_status()
                body = response.json()
                break
            except httpx.TimeoutException:
                if attempt < transient_retries:
                    await asyncio.sleep(retry_backoff_seconds * (attempt + 1))
                    continue
                return None, "openrouter_timeout"
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status == 401:
                    return None, "openrouter_auth_failed"
                if status in (429, 500, 502, 503, 504):
                    if attempt < transient_retries:
                        await asyncio.sleep(retry_backoff_seconds * (attempt + 1))
                        continue
                    return None, f"openrouter_transient_{status}"
                return None, f"openrouter_http_{status}"
            except httpx.HTTPError:
                if attempt < transient_retries:
                    await asyncio.sleep(retry_backoff_seconds * (attempt + 1))
                    continue
                return None, "openrouter_network_error"
            except Exception:  # noqa: BLE001
                return None, "openrouter_unexpected_error"

    if not body:
        return None, "openrouter_empty_response"

    choices = body.get("choices", [])
    if not choices:
        return None, "openrouter_empty_choices"
    message = choices[0].get("message", {})
    content = message.get("content", "")
    data = _extract_json(content)
    if not data:
        return None, "openrouter_invalid_json"

    analysis = _merge_ai_insights(
        heuristic_analysis,
        data,
        provider="openrouter",
        provider_meta={"openrouter_model_used": model},
    )
    return analysis, None


async def _gemini_analysis(snapshot: dict[str, Any], heuristic_analysis: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    primary_key = os.getenv("GEMINI_API_KEY", "").strip()
    backup_key = os.getenv("GEMINI_API_KEY_BACKUP", "").strip()
    extra_keys = [item.strip() for item in os.getenv("GEMINI_API_KEYS", "").split(",") if item.strip()]

    api_keys: list[str] = []
    for key in [primary_key, backup_key, *extra_keys]:
        if key and key not in api_keys:
            api_keys.append(key)

    if not api_keys:
        return None, "no_api_key"

    compressed_snapshot = compress_snapshot(snapshot)
    prompt = build_advanced_prompt(compressed_snapshot, heuristic_analysis, provider_name="Gemini")
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "topK": 40,
            "topP": 0.95,
            "maxOutputTokens": 600,
        },
    }

    models_to_try: list[str] = []
    env_model = os.getenv("GEMINI_MODEL", "").strip()
    if env_model:
        models_to_try.append(env_model)
    for candidate in ("gemini-2.5-flash", "gemini-flash-latest", "gemini-2.0-flash"):
        if candidate not in models_to_try:
            models_to_try.append(candidate)

    timeout_seconds = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "60"))
    transient_retries = int(os.getenv("GEMINI_TRANSIENT_RETRIES", "2"))
    retry_backoff_seconds = float(os.getenv("GEMINI_RETRY_BACKOFF_SECONDS", "1.0"))

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        last_reason = "gemini_unexpected_error"
        for key_index, api_key in enumerate(api_keys):
            key_rate_limited = False
            for model in models_to_try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                body: dict[str, Any] | None = None
                for attempt in range(transient_retries + 1):
                    try:
                        response = await client.post(url, json=payload)
                        response.raise_for_status()
                        body = response.json()
                        break
                    except httpx.TimeoutException:
                        last_reason = f"gemini_timeout:{model}"
                        if attempt < transient_retries:
                            await asyncio.sleep(retry_backoff_seconds * (attempt + 1))
                            continue
                        break
                    except httpx.HTTPStatusError as exc:
                        status = exc.response.status_code
                        if status == 404:
                            last_reason = f"gemini_model_not_found:{model}"
                            break
                        if status == 401:
                            last_reason = "gemini_auth_failed"
                            break
                        if status == 429:
                            last_reason = f"gemini_quota_or_rate_limit:{model}"
                            key_rate_limited = True
                            break
                        if status in (500, 502, 503, 504):
                            last_reason = f"gemini_transient_{status}:{model}"
                            if attempt < transient_retries:
                                await asyncio.sleep(retry_backoff_seconds * (attempt + 1))
                                continue
                            break
                        return None, f"gemini_http_{status}"
                    except httpx.HTTPError:
                        last_reason = f"gemini_network_error:{model}"
                        if attempt < transient_retries:
                            await asyncio.sleep(retry_backoff_seconds * (attempt + 1))
                            continue
                        break
                    except Exception:  # noqa: BLE001
                        return None, "gemini_unexpected_error"

                if key_rate_limited:
                    break

                if not body:
                    continue

                candidates = body.get("candidates", [])
                if not candidates:
                    last_reason = f"gemini_empty_candidates:{model}"
                    continue
                parts = candidates[0].get("content", {}).get("parts", [])
                text = "".join(part.get("text", "") for part in parts)
                data = _extract_json(text)
                if not data:
                    last_reason = f"gemini_invalid_json:{model}"
                    continue
                analysis = _merge_ai_insights(
                    heuristic_analysis,
                    data,
                    provider="gemini",
                    provider_meta={"gemini_model_used": model, "gemini_key_slot": key_index + 1},
                )
                return analysis, None

            continue

    return None, last_reason


async def analyze_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    start = time.perf_counter()
    repo_full_name = snapshot.get("repo", {}).get("full_name")
    use_cache = os.getenv("GEMINI_CACHE_ENABLED", "true").lower() == "true"

    cached = get_cached_analysis(repo_full_name, snapshot) if use_cache and repo_full_name else None
    if cached:
        analysis = dict(cached)
        analysis["cache_hit"] = True
        analysis["analyzed_at"] = datetime.now(UTC).isoformat()
        analysis["repo_full_name"] = repo_full_name
        ANALYSIS_METRICS["total"] += 1
        ANALYSIS_METRICS["cache_hit"] += 1
        ANALYSIS_METRICS[analysis.get("generated_by", "heuristic")] = ANALYSIS_METRICS.get(analysis.get("generated_by", "heuristic"), 0) + 1
        latency_ms = round((time.perf_counter() - start) * 1000)
        analysis["performance"] = {
            "analysis_duration_ms": latency_ms,
            "cache_hit": True,
            "provider": analysis.get("generated_by", "heuristic"),
        }
        logger.info(
            "analysis_complete repo=%s provider=%s cache_hit=%s fallback_reason=%s latency_ms=%s metrics=%s",
            repo_full_name,
            analysis.get("generated_by", "heuristic"),
            True,
            analysis.get("fallback_reason"),
            latency_ms,
            ANALYSIS_METRICS,
        )
        return analysis

    heuristic_analysis = _heuristic_analysis(snapshot)
    ai_result, fallback_reason = await _openrouter_analysis(snapshot, heuristic_analysis)
    if not ai_result:
        ai_result, fallback_reason = await _gemini_analysis(snapshot, heuristic_analysis)

    if ai_result:
        analysis = ai_result
        analysis["fallback_reason"] = None
    else:
        analysis = heuristic_analysis
        analysis["fallback_reason"] = fallback_reason or "heuristic_by_design"

    if use_cache and repo_full_name:
        cache_payload = dict(analysis)
        cache_payload.pop("cache_hit", None)
        cache_analysis(repo_full_name, snapshot, cache_payload)

    ANALYSIS_METRICS["total"] += 1
    generated_by = analysis.get("generated_by", "heuristic")
    ANALYSIS_METRICS[generated_by] = ANALYSIS_METRICS.get(generated_by, 0) + 1

    analysis["analyzed_at"] = datetime.now(UTC).isoformat()
    analysis["repo_full_name"] = repo_full_name

    latency_ms = round((time.perf_counter() - start) * 1000)
    analysis["performance"] = {
        "analysis_duration_ms": latency_ms,
        "cache_hit": False,
        "provider": generated_by,
    }
    logger.info(
        "analysis_complete repo=%s provider=%s cache_hit=%s fallback_reason=%s latency_ms=%s metrics=%s",
        repo_full_name,
        generated_by,
        False,
        analysis.get("fallback_reason"),
        latency_ms,
        ANALYSIS_METRICS,
    )
    return analysis

