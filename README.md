# GitHub Code Review Agent

> A microservices system that inspects a public GitHub repository, analyzes its codebase quality, and stores review reports for comparison over time.

> See [`GETTING_STARTED.md`](GETTING_STARTED.md) for setup instructions and workflow guide.

---

## Team Members

| Name | Student ID |
|------|------------|
|Nguyễn Nhật Hưng|B22DCDT148| 

---

## Business Process

User submits a public GitHub repo URL. The gateway orchestrates repository inspection, AI-assisted analysis, and report persistence. The frontend then renders the score, findings, and historical comparisons.

---

## Architecture

```mermaid
graph LR
    U[User] --> FE[Frontend :3000]
    FE --> GW[API Gateway :8080]
    GW --> SA[repo-fetcher-service :5001]
    GW --> SB[analyzer-service :5002]
    GW --> SC[report-store-service :5003]
    SA --> DB1[(SQLite Cache)]
    SB --> DB2[(SQLite Analysis Log)]
    SC --> DB3[(SQLite Reports)]
```

| Component | Responsibility | Tech Stack | Port |
|-----------|----------------|------------|------|
| Frontend | Dashboard, repo input, history, comparison | HTML/CSS/JavaScript | 3000 |
| Gateway | Orchestrates the review flow | FastAPI | 8080 |
| repo-fetcher-service | Fetches GitHub metadata and repo structure | FastAPI + httpx | 5001 |
| analyzer-service | Reviews snapshots with AI + advanced heuristics | FastAPI + httpx | 5002 |
| report-store-service | Persists reports and compares past runs | FastAPI + SQLite | 5003 |

> Full documentation: [`docs/architecture.md`](docs/architecture.md) · [`docs/analysis-and-design.md`](docs/analysis-and-design.md)

---

## Getting Started

```bash
cp .env.example .env
docker compose up --build
```

Some noteable .env setting:
- `GITHUB_TOKEN` In personal access tokens, get a new token (Fine-grained personal access tokens is advisable)
- `GEMINI_API_KEY` Access Google AI Studio to get an api key
- `GEMINI_MODEL=gemini-flash-latest` My setting while using free-tier

### Verify

```bash
http://localhost:8080/health
http://localhost:5001/health
http://localhost:5002/health
http://localhost:5003/health
```

---

## API Documentation

- [repo-fetcher-service — OpenAPI Spec](docs/api-specs/repo-fetcher-service.yaml)
- [analyzer-service — OpenAPI Spec](docs/api-specs/analyzer-service.yaml)
- [report-store-service — OpenAPI Spec](docs/api-specs/report-store-service.yaml)

---

See [`docs/architecture.md`](docs/architecture.md) for the full implementation plan.



