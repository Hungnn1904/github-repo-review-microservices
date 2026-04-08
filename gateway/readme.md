# API Gateway

## Overview

The gateway is the single public entry point. It coordinates the full review flow:
1. fetch repository metadata from repo-fetcher-service
2. analyze the snapshot in analyzer-service
3. store the report in report-store-service

## Responsibilities

- request orchestration
- CORS handling for the frontend
- upstream error normalization
- report lookup and comparison proxying

## Tech Stack

| Component | Choice |
|-----------|--------|
| Framework | FastAPI |

## Routing Table

| External Path | Target Service | Internal URL |
|---------------|----------------|--------------|
| `/api/analyze` | Orchestrated flow | `repo-fetcher-service` -> `analyzer-service` -> `report-store-service` |
| `/api/reports/*` | report-store-service | `http://report-store-service:5000/*` |

## Running

```bash
docker compose up gateway --build
```

## Notes

- Use service names, not `localhost`, for upstream URLs inside Docker.
- The gateway exposes port 8080 to the host.
