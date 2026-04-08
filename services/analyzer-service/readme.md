# Repo Analyzer Service

## Overview

`analyzer-service` turns the repository snapshot into a review report.

It performs:
- heuristic scoring when no AI key is configured
- Gemini-backed analysis when `GEMINI_API_KEY` is available
- report logging for later review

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
| POST | `/analyze` | Analyze a repository snapshot |
| GET | `/analysis` | List analysis runs |

> Full API specification: [`docs/api-specs/analyzer-service.yaml`](../../docs/api-specs/analyzer-service.yaml)

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GEMINI_API_KEY` | Optional Gemini API key | empty |
| `GEMINI_MODEL` | Gemini model name | `gemini-flash-latest` |

## Running Locally

```bash
docker compose up analyzer-service --build
```



