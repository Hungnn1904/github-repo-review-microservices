# GitHub Code Review Agent

> A microservices system that inspects a public GitHub repository, analyzes codebase quality, and stores report history with detailed drill-down per run.

> See [`GETTING_STARTED.md`](GETTING_STARTED.md) for setup instructions and workflow guide.

---

## Team Members

| Name | Student ID |
|------|------------|
|Nguyễn Nhật Hưng|B22DCDT148| 

---

## Business Process

Submits a public GitHub repo URL. Gateway orchestrates repository inspection, AI-assisted analysis, and build report.

## Architecture

```mermaid
graph LR
    U[User] --> FE[Frontend :3000]
    FE --> GW[API Gateway :8080]
    GW --> SA[repo-fetcher-service :5000]
    GW --> SB[analyzer-service :5000]
    GW --> SC[report-store-service :5000]
    SA --> DB1[(SQLite Cache)]
    SB --> DB2[(SQLite Analysis Log)]
    SC --> DB3[(SQLite Reports)]
```

| Component | Responsibility | Tech Stack | Host Port | Container Port |
|-----------|----------------|------------|-----------|----------------|
| Frontend | Dashboard, repo input, history, detailed report cards | HTML/CSS/JavaScript | 3000 | 3000 |
| Gateway | Orchestrates the review flow | FastAPI | 8080 | 8000 |
| repo-fetcher-service | Fetches GitHub metadata and repo structure | FastAPI + httpx | 5001 | 5000 |
| analyzer-service | Reviews snapshots with AI + advanced heuristics | FastAPI + httpx | 5002 | 5000 |
| report-store-service | Persists reports and serves report history/detail | FastAPI + SQLite | 5003 | 5000 |

Notes:
- Use **host ports** (`8080`, `5001`, `5002`, `5003`) only when calling services from your browser or local machine.
- Use **service name + container port** (for example, `http://report-store-service:5000`) for inter-service calls inside Docker.

> Full documentation: [`docs/architecture.md`](docs/architecture.md) · [`docs/analysis-and-design.md`](docs/analysis-and-design.md)

---

## Getting Started

```bash
cp .env.example .env
docker compose up --build
```

Some noteable .env setting:
- `GITHUB_TOKEN` In personal access tokens, get a new token (Fine-grained personal access tokens is advisable)
- `OPENROUTER_API_KEY` Access OpenRouter dashboard to get an API key
- `OPENROUTER_MODEL=google/gemini-2.5-flash` Recommended default model
- `GEMINI_API_KEY` Optional fallback key from Google AI Studio
- `GEMINI_MODEL=gemini-flash-latest` Optional fallback model while using free-tier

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

## Scoring Output

The frontend now presents score details in two layers:

- **Total score**: final score in range `0-100`.
- **Detailed score breakdown**: 4 weighted component contributions derived directly from raw scores.

For each criterion, the UI shows:

- **Raw**: criterion score on `0-100` before applying weight.
- **Weight**: criterion ratio in the weighted rubric.
- **Contribution**: criterion points after applying weight and rounding (`round(raw * weight)`).

Formula:

- `criterion_contribution = round(raw_score * weight)`
- `total_score = documentation_contribution + engineering_contribution + activity_contribution + maintainability_contribution`
- `overall_score` is recomputed from weighted breakdown to keep response fields consistent.

Rubric weights:

- Documentation `25%`
- Engineering `35%`
- Activity `20%`
- Maintainability `20%`

The **Scoring rubric reference** panel remains visible as a separate reference block, while **Detailed score breakdown** focuses on concrete points and per-criterion comments for each analysis run.

Additional frontend outputs:

- **Repository metrics table** and **Process quality metrics table** for fetched signals.
- **Analyze performance panel** with snapshot fetch latency, GitHub API call counts, and analyzer runtime.
- **Report history detail cards** (expand/collapse per report) to inspect stored score breakdown, review notes, and run performance.

Heuristic scoring always produces the score. If OpenRouter and Gemini are both unavailable, the service still returns the heuristic report and simply skips AI enrichment.

See [`docs/architecture.md`](docs/architecture.md) for the full rationale and incremental implementation plan.



