from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

import httpx


logger = logging.getLogger(__name__)


class GitHubAPIError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def parse_repo_url(repo_url: str) -> tuple[str, str]:
    parsed = urlparse(repo_url.strip())
    if parsed.netloc not in {"github.com", "www.github.com"}:
        raise ValueError("Only public GitHub repository URLs are supported")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        raise ValueError("Repository URL must include owner and repository name")
    owner = parts[0]
    repo = parts[1].removesuffix(".git")
    return owner, repo


class GitHubClient:
    def __init__(self, token: str | None = None, api_base_url: str = "https://api.github.com") -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        self._performance: dict[str, float] = {
            "github_api_calls": 0,
            "github_api_failures": 0,
            "github_api_time_ms": 0.0,
        }

    async def _request(self, path: str, params: dict[str, Any] | None = None) -> Any:
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(base_url=self.api_base_url, timeout=30.0, headers=self.headers) as client:
                response = await client.get(path, params=params)
                response.raise_for_status()
                if response.headers.get("content-type", "").startswith("application/json"):
                    return response.json()
                return response.text
        except httpx.TimeoutException as exc:
            self._performance["github_api_failures"] += 1
            raise GitHubAPIError(504, "GitHub API timeout. Please try again.") from exc
        except httpx.HTTPStatusError as exc:
            self._performance["github_api_failures"] += 1
            status = exc.response.status_code
            if status == 401:
                raise GitHubAPIError(401, "GitHub authentication failed. Check GITHUB_TOKEN.") from exc
            if status == 403:
                remaining = exc.response.headers.get("x-ratelimit-remaining")
                if remaining == "0":
                    raise GitHubAPIError(429, "GitHub rate limit exceeded. Try again later or configure GITHUB_TOKEN.") from exc
                raise GitHubAPIError(403, "Access denied by GitHub. Repository may be private or token lacks permission.") from exc
            if status == 404:
                raise GitHubAPIError(404, "Repository not found or private.") from exc
            if status >= 500:
                raise GitHubAPIError(502, "GitHub API is currently unavailable. Please retry.") from exc
            raise GitHubAPIError(status, f"GitHub API request failed with status {status}.") from exc
        except httpx.HTTPError as exc:
            self._performance["github_api_failures"] += 1
            raise GitHubAPIError(502, "Cannot reach GitHub API right now.") from exc
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            self._performance["github_api_calls"] += 1
            self._performance["github_api_time_ms"] += elapsed_ms

    async def inspect_repository(self, repo_url: str) -> dict[str, Any]:
        inspect_started = time.perf_counter()
        owner, repo = parse_repo_url(repo_url)
        repo_data = await self._request(f"/repos/{owner}/{repo}")
        branch = repo_data["default_branch"]

        commits_since = (datetime.now(UTC) - timedelta(days=90)).isoformat()

        (
            languages,
            contributors,
            open_pulls,
            closed_pulls,
            commits,
            latest_commits,
            releases,
            closed_issues_count,
            all_issues,
            readme,
            tree_result,
        ) = await asyncio.gather(
            self._safe_request(f"/repos/{owner}/{repo}/languages", default={}),
            self._safe_request(f"/repos/{owner}/{repo}/contributors", params={"per_page": 30}, default=[]),
            self._safe_request(f"/repos/{owner}/{repo}/pulls", params={"state": "open", "per_page": 50}, default=[]),
            self._safe_request(f"/repos/{owner}/{repo}/pulls", params={"state": "closed", "per_page": 100}, default=[]),
            self._safe_request(
                f"/repos/{owner}/{repo}/commits",
                params={"since": commits_since, "per_page": 100},
                default=[],
            ),
            self._safe_request(f"/repos/{owner}/{repo}/commits", params={"per_page": 1}, default=[]),
            self._safe_request(f"/repos/{owner}/{repo}/releases", params={"per_page": 100}, default=[]),
            self._search_closed_issues_count(owner, repo),
            self._safe_request(f"/repos/{owner}/{repo}/issues", params={"state": "all", "per_page": 100}, default=[]),
            self._fetch_readme(owner, repo),
            self._fetch_tree(owner, repo, branch),
        )

        tree, tree_warning = tree_result

        top_level = sorted({path.split("/")[0] for path in tree if path})
        has_tests = any(re.search(r"(^|/)(test|tests|__tests__|specs?)(/|$)", path, re.I) for path in tree)
        has_dockerfile = any(path.lower().endswith("dockerfile") for path in tree)
        has_ci = any(path.startswith(".github/workflows/") for path in tree)
        latest_commit_date = self._latest_commit_date(latest_commits)
        commit_consistency = self._commit_consistency(commits)
        contributor_retention = self._contributor_retention(commits)
        pr_metrics = self._pr_metrics(open_pulls, closed_pulls)

        watchers = repo_data.get("watchers_count", 0)
        forks = repo_data.get("forks_count", 0)
        open_issues = repo_data.get("open_issues_count", 0)
        issue_resolution_rate = 0.0
        total_issue_volume = closed_issues_count + open_issues
        if total_issue_volume > 0:
            issue_resolution_rate = closed_issues_count / total_issue_volume

        issue_metrics = self._issue_metrics(all_issues)
        readme_sections = self._readme_sections(readme)
        inspect_duration_ms = round((time.perf_counter() - inspect_started) * 1000)
        github_api_calls = int(self._performance["github_api_calls"])
        github_api_time_ms = float(self._performance["github_api_time_ms"])
        github_avg_latency_ms = round(github_api_time_ms / github_api_calls, 2) if github_api_calls > 0 else 0.0

        return {
            "source": "live",
            "fetched_at": datetime.now(UTC).isoformat(),
            "repo_url": repo_url,
            "repo": {
                "owner": owner,
                "name": repo,
                "full_name": repo_data["full_name"],
                "html_url": repo_data["html_url"],
                "description": repo_data.get("description"),
                "default_branch": branch,
                "primary_language": repo_data.get("language"),
                "stars": repo_data.get("stargazers_count", 0),
                "watchers": watchers,
                "forks": forks,
                "is_fork": bool(repo_data.get("fork", False)),
                "open_issues": open_issues,
                "closed_issues": closed_issues_count,
                "issue_resolution_rate": round(issue_resolution_rate, 3),
                "bug_label_ratio": issue_metrics["bug_label_ratio"],
                "stale_open_issue_ratio": issue_metrics["stale_open_issue_ratio"],
                "topics": repo_data.get("topics", []) if isinstance(repo_data.get("topics", []), list) else [],
                "release_count": len(releases) if isinstance(releases, list) else 0,
                "updated_at": repo_data.get("updated_at"),
                "created_at": repo_data.get("created_at"),
            },
            "documentation": {
                "readme_present": bool(readme),
                "readme_excerpt": readme[:1200] if readme else "",
                "readme_length": len(readme or ""),
                "readme_sections": readme_sections,
                "readme_sections_score": len(readme_sections),
            },
            "structure": {
                "top_level_paths": top_level[:25],
                "sample_paths": tree[:80],
                "has_tests": has_tests,
                "has_dockerfile": has_dockerfile,
                "has_ci": has_ci,
            },
            "activity": {
                "contributor_count": len(contributors) if isinstance(contributors, list) else 0,
                "open_pull_requests": len(open_pulls) if isinstance(open_pulls, list) else 0,
                "commit_count_90d": len(commits) if isinstance(commits, list) else 0,
                "recent_commit_authors": self._unique_authors(commits),
                "latest_commit_date": latest_commit_date,
                "commit_consistency": commit_consistency,
                "contributor_retention": contributor_retention,
                "pr_merge_rate": pr_metrics["pr_merge_rate"],
                "stale_open_pr_ratio": pr_metrics["stale_open_pr_ratio"],
                "avg_pr_merge_hours": pr_metrics["avg_pr_merge_hours"],
            },
            "languages": languages,
            "metadata": {
                "tree_warning": tree_warning,
                "performance": {
                    "inspect_duration_ms": inspect_duration_ms,
                    "github_api_calls": github_api_calls,
                    "github_api_failures": int(self._performance["github_api_failures"]),
                    "github_api_total_time_ms": round(github_api_time_ms, 2),
                    "github_api_avg_latency_ms": github_avg_latency_ms,
                },
            },
        }

    async def _safe_request(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        default: Any = None,
    ) -> Any:
        try:
            return await self._request(path, params=params)
        except GitHubAPIError as exc:
            logger.warning("GitHub request failed path=%s params=%s: %s", path, params, exc.message)
            return default

    async def _fetch_readme(self, owner: str, repo: str) -> str:
        async with httpx.AsyncClient(base_url=self.api_base_url, timeout=30.0, headers={**self.headers, "Accept": "application/vnd.github.raw"}) as client:
            response = await client.get(f"/repos/{owner}/{repo}/readme")
            if response.status_code == 404:
                return ""
            response.raise_for_status()
            return response.text

    async def _fetch_tree(self, owner: str, repo: str, branch: str) -> tuple[list[str], str | None]:
        try:
            tree_data = await self._request(f"/repos/{owner}/{repo}/git/trees/{branch}", params={"recursive": "1"})
        except GitHubAPIError as exc:
            warning = f"tree_fetch_failed:{exc.status_code}:{exc.message}"
            logger.warning("Tree fetch failed for %s/%s: %s", owner, repo, warning)
            return [], warning
        except httpx.HTTPError as exc:
            warning = f"tree_fetch_failed:httpx:{exc}"
            logger.warning("Tree fetch failed for %s/%s: %s", owner, repo, warning)
            return [], warning
        except Exception as exc:  # noqa: BLE001
            warning = f"tree_fetch_failed:unexpected:{exc}"
            logger.warning("Tree fetch failed for %s/%s: %s", owner, repo, warning)
            return [], warning
        paths = [item.get("path", "") for item in tree_data.get("tree", []) if item.get("path")]
        return paths, None

    async def _search_closed_issues_count(self, owner: str, repo: str) -> int:
        try:
            result = await self._request(
                "/search/issues",
                params={"q": f"repo:{owner}/{repo} is:issue is:closed", "per_page": 1},
            )
            if isinstance(result, dict):
                return int(result.get("total_count", 0) or 0)
        except GitHubAPIError as exc:
            logger.warning("Closed issues search failed for %s/%s: %s", owner, repo, exc.message)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Closed issues search failed for %s/%s: %s", owner, repo, exc)
        return 0

    @staticmethod
    def _readme_sections(readme: str) -> list[str]:
        if not readme:
            return []
        lowered = readme.lower()
        section_patterns = {
            "install": ["install", "installation", "getting started"],
            "usage": ["usage", "how to use", "examples"],
            "contributing": ["contributing", "contribute"],
            "architecture": ["architecture", "design", "system overview"],
            "testing": ["test", "testing", "run tests"],
        }
        found: list[str] = []
        for section, keywords in section_patterns.items():
            if any(keyword in lowered for keyword in keywords):
                found.append(section)
        return found

    @staticmethod
    def _commit_consistency(commits: list[dict[str, Any]] | Any) -> float:
        if not isinstance(commits, list) or not commits:
            return 0.0
        active_weeks: set[str] = set()
        for commit in commits:
            date_text = (
                commit.get("commit", {}).get("committer", {}).get("date")
                or commit.get("commit", {}).get("author", {}).get("date")
            )
            if not date_text:
                continue
            try:
                dt = datetime.fromisoformat(date_text.replace("Z", "+00:00")).astimezone(UTC)
                iso_year, iso_week, _ = dt.isocalendar()
                active_weeks.add(f"{iso_year}-{iso_week}")
            except ValueError:
                continue
        # 90 days is roughly 13 weeks.
        return round(min(1.0, len(active_weeks) / 13), 3)

    @staticmethod
    def _contributor_retention(commits: list[dict[str, Any]] | Any) -> float:
        if not isinstance(commits, list) or not commits:
            return 0.0
        author_commits: dict[str, int] = {}
        for commit in commits:
            name = commit.get("commit", {}).get("author", {}).get("name")
            if not name:
                continue
            author_commits[name] = author_commits.get(name, 0) + 1
        if not author_commits:
            return 0.0
        repeat_contributors = sum(1 for count in author_commits.values() if count >= 2)
        return round(repeat_contributors / len(author_commits), 3)

    @staticmethod
    def _pr_metrics(open_pulls: list[dict[str, Any]] | Any, closed_pulls: list[dict[str, Any]] | Any) -> dict[str, float]:
        open_items = open_pulls if isinstance(open_pulls, list) else []
        closed_items = closed_pulls if isinstance(closed_pulls, list) else []

        stale_open = 0
        now = datetime.now(UTC)
        for pr in open_items:
            created_at = pr.get("created_at")
            if not created_at:
                continue
            try:
                created_dt = datetime.fromisoformat(created_at.replace("Z", "+00:00")).astimezone(UTC)
                if (now - created_dt).days > 30:
                    stale_open += 1
            except ValueError:
                continue

        merged_prs = [pr for pr in closed_items if pr.get("merged_at")]
        pr_merge_rate = round(len(merged_prs) / len(closed_items), 3) if closed_items else 0.0
        stale_open_pr_ratio = round(stale_open / len(open_items), 3) if open_items else 0.0

        merge_durations: list[float] = []
        for pr in merged_prs:
            created_at = pr.get("created_at")
            merged_at = pr.get("merged_at")
            if not created_at or not merged_at:
                continue
            try:
                created_dt = datetime.fromisoformat(created_at.replace("Z", "+00:00")).astimezone(UTC)
                merged_dt = datetime.fromisoformat(merged_at.replace("Z", "+00:00")).astimezone(UTC)
                merge_durations.append((merged_dt - created_dt).total_seconds() / 3600)
            except ValueError:
                continue

        avg_pr_merge_hours = round(sum(merge_durations) / len(merge_durations), 2) if merge_durations else 0.0
        return {
            "pr_merge_rate": pr_merge_rate,
            "stale_open_pr_ratio": stale_open_pr_ratio,
            "avg_pr_merge_hours": avg_pr_merge_hours,
        }

    @staticmethod
    def _issue_metrics(issues: list[dict[str, Any]] | Any) -> dict[str, float]:
        issue_items = issues if isinstance(issues, list) else []
        # /issues endpoint includes pull requests; ignore them.
        pure_issues = [item for item in issue_items if "pull_request" not in item]
        if not pure_issues:
            return {"bug_label_ratio": 0.0, "stale_open_issue_ratio": 0.0}

        bug_labeled = 0
        open_issues = 0
        stale_open = 0
        now = datetime.now(UTC)

        for issue in pure_issues:
            labels = issue.get("labels", [])
            if isinstance(labels, list):
                if any(str(label.get("name", "")).lower() == "bug" for label in labels if isinstance(label, dict)):
                    bug_labeled += 1

            if str(issue.get("state", "")).lower() == "open":
                open_issues += 1
                created_at = issue.get("created_at")
                if created_at:
                    try:
                        created_dt = datetime.fromisoformat(created_at.replace("Z", "+00:00")).astimezone(UTC)
                        if (now - created_dt).days > 30:
                            stale_open += 1
                    except ValueError:
                        continue

        bug_label_ratio = round(bug_labeled / len(pure_issues), 3)
        stale_open_issue_ratio = round(stale_open / open_issues, 3) if open_issues else 0.0
        return {"bug_label_ratio": bug_label_ratio, "stale_open_issue_ratio": stale_open_issue_ratio}

    @staticmethod
    def _latest_commit_date(commits: list[dict[str, Any]] | Any) -> str | None:
        if not isinstance(commits, list) or not commits:
            return None
        commit_date = commits[0].get("commit", {}).get("committer", {}).get("date")
        if commit_date:
            return commit_date
        commit_date = commits[0].get("commit", {}).get("author", {}).get("date")
        return commit_date

    @staticmethod
    def _unique_authors(commits: list[dict[str, Any]] | Any) -> list[str]:
        authors: list[str] = []
        if not isinstance(commits, list):
            return authors
        for commit in commits:
            name = commit.get("commit", {}).get("author", {}).get("name")
            if name and name not in authors:
                authors.append(name)
        return authors[:10]

