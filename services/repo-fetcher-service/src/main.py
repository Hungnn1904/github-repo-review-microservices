from datetime import UTC, datetime
import os

from fastapi import FastAPI, HTTPException

from github_client import GitHubAPIError, GitHubClient, parse_repo_url
from schemas import RepoInspectRequest
from storage import get_latest_snapshot, init_db, save_snapshot


app = FastAPI(title="Repo Fetcher", version="1.0.0")


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/repos/inspect")
async def inspect_repo(request: RepoInspectRequest) -> dict:
    try:
        owner, repo = parse_repo_url(request.repo_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    full_name = f"{owner}/{repo}"
    if not request.refresh:
        cached = get_latest_snapshot(full_name)
        if cached:
            cached["source"] = "cache"
            return cached

    client = GitHubClient(
        token=os.getenv("GITHUB_TOKEN"),
        api_base_url=os.getenv("GITHUB_API_BASE_URL", "https://api.github.com"),
    )
    try:
        snapshot = await client.inspect_repository(request.repo_url)
    except GitHubAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"GitHub inspection failed: {exc}") from exc

    save_snapshot(full_name, snapshot, snapshot["fetched_at"])
    return snapshot

