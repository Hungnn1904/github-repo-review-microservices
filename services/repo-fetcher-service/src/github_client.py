from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

import httpx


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

    async def _request(self, path: str, params: dict[str, Any] | None = None) -> Any:
        try:
            async with httpx.AsyncClient(base_url=self.api_base_url, timeout=30.0, headers=self.headers) as client:
                response = await client.get(path, params=params)
                response.raise_for_status()
                if response.headers.get("content-type", "").startswith("application/json"):
                    return response.json()
                return response.text
        except httpx.TimeoutException as exc:
            raise GitHubAPIError(504, "GitHub API timeout. Please try again.") from exc
        except httpx.HTTPStatusError as exc:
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
            raise GitHubAPIError(502, "Cannot reach GitHub API right now.") from exc

    async def inspect_repository(self, repo_url: str) -> dict[str, Any]:
        owner, repo = parse_repo_url(repo_url)
        repo_data = await self._request(f"/repos/{owner}/{repo}")
        branch = repo_data["default_branch"]

        languages = await self._request(f"/repos/{owner}/{repo}/languages")
        contributors = await self._request(f"/repos/{owner}/{repo}/contributors", params={"per_page": 10})
        pulls = await self._request(f"/repos/{owner}/{repo}/pulls", params={"state": "open", "per_page": 20})
        commits_since = (datetime.now(UTC) - timedelta(days=90)).isoformat()
        commits = await self._request(
            f"/repos/{owner}/{repo}/commits",
            params={"since": commits_since, "per_page": 100},
        )
        readme = await self._fetch_readme(owner, repo)
        tree = await self._fetch_tree(owner, repo, branch)

        top_level = sorted({path.split("/")[0] for path in tree if path})
        has_tests = any(re.search(r"(^|/)(test|tests|__tests__|specs?)(/|$)", path, re.I) for path in tree)
        has_dockerfile = any(path.lower().endswith("dockerfile") for path in tree)
        has_ci = any(path.startswith(".github/workflows/") for path in tree)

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
                "forks": repo_data.get("forks_count", 0),
                "open_issues": repo_data.get("open_issues_count", 0),
                "updated_at": repo_data.get("updated_at"),
                "created_at": repo_data.get("created_at"),
            },
            "documentation": {
                "readme_present": bool(readme),
                "readme_excerpt": readme[:1200] if readme else "",
                "readme_length": len(readme or ""),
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
                "open_pull_requests": len(pulls) if isinstance(pulls, list) else 0,
                "commit_count_90d": len(commits) if isinstance(commits, list) else 0,
                "recent_commit_authors": self._unique_authors(commits),
            },
            "languages": languages,
        }

    async def _fetch_readme(self, owner: str, repo: str) -> str:
        async with httpx.AsyncClient(base_url=self.api_base_url, timeout=30.0, headers={**self.headers, "Accept": "application/vnd.github.raw"}) as client:
            response = await client.get(f"/repos/{owner}/{repo}/readme")
            if response.status_code == 404:
                return ""
            response.raise_for_status()
            return response.text

    async def _fetch_tree(self, owner: str, repo: str, branch: str) -> list[str]:
        try:
            tree_data = await self._request(f"/repos/{owner}/{repo}/git/trees/{branch}", params={"recursive": "1"})
        except httpx.HTTPStatusError:
            return []
        paths = [item.get("path", "") for item in tree_data.get("tree", []) if item.get("path")]
        return paths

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

