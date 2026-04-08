# Report Store Service

## Overview

`report-store-service` persists the final review reports and exposes comparison endpoints so the UI can revisit prior analyses.

## Tech Stack

| Component | Choice |
|-----------|--------|
| Language | Python |
| Framework | FastAPI |
| Storage | SQLite |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| POST | `/reports` | Store a report |
| GET | `/reports` | List reports |
| GET | `/reports/{report_id}` | Get report detail |
| GET | `/reports/compare` | Compare two reports |

> Full API specification: [`docs/api-specs/report-store-service.yaml`](../../docs/api-specs/report-store-service.yaml)

## Running Locally

```bash
docker compose up report-store-service --build
```
