from __future__ import annotations

import asyncio
import json
import os
import re
from datetime import UTC, datetime
from typing import Any

import httpx

from advanced_prompting import build_advanced_prompt, compress_snapshot
from cache import cache_analysis, get_cached_analysis


RUBRIC_VERSION = "v2.2"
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


def _normalize_breakdown(breakdown: dict[str, Any] | None) -> dict[str, int]:
    values = breakdown if isinstance(breakdown, dict) else {}
    return {
        "documentation": _bounded(values.get("documentation", 0)),
        "engineering": _bounded(values.get("engineering", 0)),
        "activity": _bounded(values.get("activity", 0)),
        "maintainability": _bounded(values.get("maintainability", 0)),
    }


def _normalize_ai_output(data: dict[str, Any], provider: str = "gemini") -> dict[str, Any]:
    raw_breakdown = data.get("breakdown")
    breakdown = _normalize_breakdown(raw_breakdown)
    raw_overall = data.get("overall_score")
    if isinstance(raw_overall, (int, float)):
        score = _bounded(int(raw_overall))
        if not isinstance(raw_breakdown, dict) or not raw_breakdown:
            breakdown = {
                "documentation": score,
                "engineering": score,
                "activity": score,
                "maintainability": score,
            }
    else:
        score = _weighted_overall_score(breakdown)
    scoring_explain = [
        "Language-agnostic weighted rubric is applied.",
        "Documentation 25%, Engineering 35%, Activity 20%, Maintainability 20%.",
        "AI scores are constrained to 0-100 and normalized to a stable response schema.",
    ]
    return {
        "generated_by": provider,
        "overall_score": score,
        "score_band": _score_band(score),
        "summary": str(data.get("summary") or "AI analysis completed."),
        "strengths": [str(item) for item in data.get("strengths", [])][:8],
        "risks": [str(item) for item in data.get("risks", [])][:8],
        "recommendations": [str(item) for item in data.get("recommendations", [])][:10],
        "breakdown": breakdown,
        "rubric_version": RUBRIC_VERSION,
        "scoring_weights": SCORING_WEIGHTS,
        "scoring_explain": scoring_explain,
    }


async def _openrouter_analysis(snapshot: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return None, "openrouter_no_api_key"

    model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash")
    compressed_snapshot = compress_snapshot(snapshot)
    prompt = build_advanced_prompt(compressed_snapshot)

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

    analysis = _normalize_ai_output(data, provider="openrouter")
    analysis["openrouter_model_used"] = model
    return analysis, None


def _heuristic_analysis(snapshot: dict[str, Any]) -> dict[str, Any]:
    repo = snapshot.get("repo", {})
    docs = snapshot.get("documentation", {})
    structure = snapshot.get("structure", {})
    activity = snapshot.get("activity", {})
    languages = snapshot.get("languages", {})
    sample_paths = structure.get("sample_paths", []) or []
    flags = _path_flags(sample_paths)

    readme_length = int(docs.get("readme_length", 0) or 0)
    commit_count = int(activity.get("commit_count_90d", 0) or 0)
    contributor_count = int(activity.get("contributor_count", 0) or 0)
    open_prs = int(activity.get("open_pull_requests", 0) or 0)
    open_issues = int(repo.get("open_issues", 0) or 0)

    language_count = len(languages) if isinstance(languages, dict) else 0
    primary_language = repo.get("primary_language")

    docs_score = 0
    docs_score += 45 if docs.get("readme_present") else 8
    docs_score += 30 if readme_length >= 1200 else 22 if readme_length >= 700 else 12 if readme_length >= 250 else 0
    docs_score += 15 if flags["has_license"] else 0
    docs_score += 5 if flags["has_contributing"] else 0
    docs_score += 5 if flags["has_changelog"] else 0

    engineering_score = 0
    engineering_score += 28 if structure.get("has_tests") else 6
    engineering_score += 24 if structure.get("has_ci") else 4
    engineering_score += 16 if structure.get("has_dockerfile") else 6
    engineering_score += 18 if flags["has_dependency_manifest"] else 6
    engineering_score += 8 if flags["has_src_dir"] else 2
    engineering_score += 6 if language_count > 1 else 3 if primary_language else 0
    # New in v2.2: Linter and GitHub Actions
    engineering_score += 8 if flags["has_linter_config"] else 2
    engineering_score += 6 if flags["has_github_workflows"] else 1

    activity_score = 0
    activity_score += 45 if commit_count >= 80 else 35 if commit_count >= 30 else 24 if commit_count >= 10 else 10
    activity_score += 35 if contributor_count >= 6 else 24 if contributor_count >= 3 else 14 if contributor_count >= 2 else 8
    activity_score += 20 if open_prs <= 8 else 12 if open_prs <= 20 else 4

    maintainability_score = 0
    maintainability_score += 45 if open_issues <= 25 else 34 if open_issues <= 120 else 20 if open_issues <= 400 else 10
    maintainability_score += 20 if flags["has_security_policy"] else 5
    maintainability_score += 20 if docs.get("readme_present") and flags["has_license"] else 8
    maintainability_score += 15 if contributor_count >= 3 else 8 if contributor_count >= 2 else 4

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
    if open_prs > 20:
        risks.append("Open pull request volume may indicate review bottlenecks.")
    if open_issues > 300:
        risks.append("Large open issue backlog suggests triage debt.")
    if not flags["has_gitignore"]:
        risks.append("No .gitignore file; unintended artifacts may be tracked.")

    recommendations: list[str] = []
    if not structure.get("has_ci"):
        recommendations.append("Add CI checks for linting, unit tests, and basic security scanning.")
    if not structure.get("has_tests"):
        recommendations.append("Introduce smoke tests and at least one critical-path test suite.")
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
            "Signals are inferred from repository metadata, tree structure, and activity.",
            "Heuristic mode is deterministic and used when AI is unavailable.",
        ],
    }


async def _gemini_analysis(snapshot: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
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
    prompt = build_advanced_prompt(compressed_snapshot)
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
                analysis = _normalize_ai_output(data)
                analysis["gemini_model_used"] = model
                analysis["gemini_key_slot"] = key_index + 1
                return analysis, None

            # Try next key when current key was rate-limited or otherwise failed.
            continue

    return None, last_reason


async def analyze_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    use_cache = os.getenv("GEMINI_CACHE_ENABLED", "true").lower() == "true"
    repo_full_name = snapshot.get("repo", {}).get("full_name")

    if use_cache and repo_full_name:
        cached = get_cached_analysis(repo_full_name, snapshot)
        if cached and cached.get("generated_by") == "gemini":
            analysis = dict(cached)
            analysis["fallback_reason"] = None
            analysis["cache_hit"] = True
            analysis["analyzed_at"] = datetime.now(UTC).isoformat()
            analysis["repo_full_name"] = repo_full_name
            return analysis

    ai_result, fallback_reason = await _openrouter_analysis(snapshot)
    if not ai_result:
        ai_result, fallback_reason = await _gemini_analysis(snapshot)

    if ai_result:
        analysis = ai_result
        analysis["fallback_reason"] = None
        if use_cache and repo_full_name:
            cache_analysis(repo_full_name, snapshot, analysis)
    else:
        analysis = _heuristic_analysis(snapshot)
        analysis["fallback_reason"] = fallback_reason or "heuristic_by_design"

    # If Gemini returned but did not provide a meaningful breakdown, keep the AI result
    # and derive the weighted score from the returned breakdown instead of downgrading.
    if analysis.get("generated_by") == "gemini":
        breakdown = analysis.get("breakdown") or {}
        if not isinstance(breakdown, dict) or not breakdown:
            analysis["breakdown"] = _normalize_breakdown(None)

    analysis["analyzed_at"] = datetime.now(UTC).isoformat()
    analysis["repo_full_name"] = snapshot.get("repo", {}).get("full_name")
    return analysis

