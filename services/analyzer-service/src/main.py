from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException

from analysis import analyze_snapshot
from schemas import AnalyzeRequest
from storage import init_db, list_runs, save_run


app = FastAPI(title="Repo Analyzer", version="1.0.0")


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze")
async def analyze(request: AnalyzeRequest) -> dict:
    if not request.snapshot:
        raise HTTPException(status_code=400, detail="snapshot is required")

    analysis = await analyze_snapshot(request.snapshot)
    record = save_run(request.repo_url, analysis.get("generated_by", "heuristic"), analysis, datetime.now(UTC).isoformat())
    return record


@app.get("/analysis")
def analysis_history(limit: int = 20) -> dict:
    return {"items": list_runs(limit=limit)}

