# Repo Fetcher Service

## Overview

`repo-fetcher-service` inspects a public GitHub repository and returns a structured snapshot for the analyzer.

It collects:
- repository metadata
- README presence and excerpt
- tree structure sample
- contributor and commit activity
- basic delivery signals such as Dockerfile and CI detection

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
| POST | `/repos/inspect` | Inspect a GitHub repo and return a snapshot |

> Full API specification: [`docs/api-specs/repo-fetcher-service.yaml`](../../docs/api-specs/repo-fetcher-service.yaml)

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GITHUB_TOKEN` | Optional GitHub token for higher rate limits | empty |
| `GITHUB_API_BASE_URL` | GitHub API base URL | `https://api.github.com` |

## Running Locally

```bash
docker compose up repo-fetcher-service --build
```



