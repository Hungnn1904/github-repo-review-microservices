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
    GW --> SA[repo-fetcher-service :5000]
    GW --> SB[analyzer-service :5000]
    GW --> SC[report-store-service :5000]
    SA --> DB1[(SQLite Cache)]
    SB --> DB2[(SQLite Analysis Log)]
    SC --> DB3[(SQLite Reports)]
```

| Component | Responsibility | Tech Stack | Host Port | Container Port |
|-----------|----------------|------------|-----------|----------------|
| Frontend | Dashboard, repo input, history, comparison | HTML/CSS/JavaScript | 3000 | 3000 |
| Gateway | Orchestrates the review flow | FastAPI | 8080 | 8000 |
| repo-fetcher-service | Fetches GitHub metadata and repo structure | FastAPI + httpx | 5001 | 5000 |
| analyzer-service | Reviews snapshots with AI + advanced heuristics | FastAPI + httpx | 5002 | 5000 |
| report-store-service | Persists reports and compares past runs | FastAPI + SQLite | 5003 | 5000 |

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

## Scoring Output Semantics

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

If Gemini is unavailable, the service falls back to heuristic analysis and still returns the same structured output schema.

### Heuristic Scoring Criteria

Heuristic mode is a deterministic rule-based fallback. It does not ask Gemini for judgment; instead it computes each raw score from repository signals:

- Documentation: README presence, README length, LICENSE, CONTRIBUTING, CHANGELOG/changes.
- Engineering: tests, CI workflow, Dockerfile, dependency manifest, src folder, language diversity.
- Activity: commits in the last 90 days, contributor count, open pull request count.
- Maintainability: open issue count, SECURITY policy, README + LICENSE combination, contributor count.

Each raw score is clamped to `0-100`, then the final score is computed with the fixed rubric weights.

### Gemini Scoring Criteria

Gemini mode uses the same four rubric categories, but the model judges them from the full snapshot and prompt instructions:

- Documentation `25%`: README depth, contributor guidance, license/security docs.
- Engineering `35%`: tests, CI quality gates, dependency manifests, delivery readiness.
- Activity `20%`: recent commits, contributor diversity, PR throughput signals.
- Maintainability `20%`: issue/PR backlog pressure, governance docs, bus-factor resilience.

Gemini is required to return strict JSON, use only evidence from the snapshot, and explain missing information lightly in `risks`.


See [`docs/architecture.md`](docs/architecture.md) for the full rationale and incremental implementation plan.



