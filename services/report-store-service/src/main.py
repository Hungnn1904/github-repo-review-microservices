from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException

from schemas import ReportCreateRequest
from storage import create_report, get_report, init_db, list_reports


app = FastAPI(title="Report Store", version="1.0.0")


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/reports")
def store_report(request: ReportCreateRequest) -> dict:
    return create_report(request.repo_url, request.snapshot, request.analysis, datetime.now(UTC).isoformat())


@app.get("/reports")
def reports(limit: int = 20) -> dict:
    return {"items": list_reports(limit=limit)}


@app.get("/reports/compare")
def compare_reports(left: int, right: int) -> dict:
    left_report = get_report(left)
    right_report = get_report(right)
    if not left_report or not right_report:
        raise HTTPException(status_code=404, detail="one or both reports not found")

    left_score = int(left_report["analysis"].get("overall_score", 0))
    right_score = int(right_report["analysis"].get("overall_score", 0))
    return {
        "left": left_report,
        "right": right_report,
        "delta": {
            "overall_score": right_score - left_score,
            "commit_count_90d": right_report["snapshot"]["activity"].get("commit_count_90d", 0)
            - left_report["snapshot"]["activity"].get("commit_count_90d", 0),
            "contributor_count": right_report["snapshot"]["activity"].get("contributor_count", 0)
            - left_report["snapshot"]["activity"].get("contributor_count", 0),
        },
    }


@app.get("/reports/{report_id}")
def report_detail(report_id: int) -> dict:
    report = get_report(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="report not found")
    return report

