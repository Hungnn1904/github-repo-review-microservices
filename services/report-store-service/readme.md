# Report Store Service

## Overview

`report-store-service` persists final review reports and exposes history/detail endpoints so the UI can revisit prior analyses. The compare endpoint remains available for API consumers.

## Tech Stack

| Component | Choice |
|-----------|--------|
| Language | Python |
| Framework | FastAPI |
| Storage | PostgreSQL |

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
