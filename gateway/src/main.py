from __future__ import annotations

import os

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    repo_url: str = Field(..., min_length=5)
    refresh: bool = False


app = FastAPI(title="API Gateway", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

SERVICE_A_URL = os.getenv("SERVICE_A_URL", "http://repo-fetcher-service:5000")
SERVICE_B_URL = os.getenv("SERVICE_B_URL", "http://analyzer-service:5000")
SERVICE_C_URL = os.getenv("SERVICE_C_URL", "http://report-store-service:5000")
TIMEOUT = float(os.getenv("GATEWAY_TIMEOUT_SECONDS", "120"))


def _upstream_error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return response.text or "Upstream request failed"
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str) and detail.strip():
            return detail
    return response.text or "Upstream request failed"


async def _post(client: httpx.AsyncClient, url: str, payload: dict) -> dict:
    response = await client.post(url, json=payload)
    response.raise_for_status()
    return response.json()


async def _get(client: httpx.AsyncClient, url: str, params: dict | None = None) -> dict:
    response = await client.get(url, params=params)
    response.raise_for_status()
    return response.json()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze_repo(request: AnalyzeRequest) -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        try:
            snapshot = await _post(client, f"{SERVICE_A_URL}/repos/inspect", {"repo_url": request.repo_url, "refresh": request.refresh})
            analysis = await _post(client, f"{SERVICE_B_URL}/analyze", {"repo_url": request.repo_url, "snapshot": snapshot})
            report = await _post(client, f"{SERVICE_C_URL}/reports", {"repo_url": request.repo_url, "snapshot": snapshot, "analysis": analysis})
        except httpx.HTTPStatusError as exc:
            raise HTTPException(status_code=exc.response.status_code, detail=_upstream_error_detail(exc.response)) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Gateway could not reach upstream service: {exc}") from exc

    return {"snapshot": snapshot, "analysis": analysis, "report": report}


@app.get("/api/reports")
async def list_reports(limit: int = 20) -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        return await _get(client, f"{SERVICE_C_URL}/reports", params={"limit": limit})


@app.get("/api/reports/compare")
async def compare_reports(left: int, right: int) -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        try:
            return await _get(client, f"{SERVICE_C_URL}/reports/compare", params={"left": left, "right": right})
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                raise HTTPException(status_code=404, detail="one or both reports not found") from exc
            raise HTTPException(status_code=exc.response.status_code, detail=_upstream_error_detail(exc.response)) from exc


@app.get("/api/reports/{report_id}")
async def report_detail(report_id: int) -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        try:
            return await _get(client, f"{SERVICE_C_URL}/reports/{report_id}")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                raise HTTPException(status_code=404, detail="report not found") from exc
            raise HTTPException(status_code=exc.response.status_code, detail=_upstream_error_detail(exc.response)) from exc

