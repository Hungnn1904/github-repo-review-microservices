# Getting Started

Ready to run as a Docker Compose application. The main deliverable is documented in [`README.md`](README.md); use this file as the practical setup guide.

---

## Prerequisites

- [Docker Desktop](https://docs.docker.com/get-docker/) with Docker Compose
- [Git](https://git-scm.com/)
- GitHub token and at least one AI provider key (OpenRouter recommended, Gemini optional).

---

## Quick Start

```bash
git clone https://github.com/jnp2018/e02-mid-project-148.git
cd e02-mid-project-148
cp .env.example .env
docker compose up --build
```

If you are using Windows PowerShell, `cp` also works as an alias for `Copy-Item`.

### Verify

```bash
http://localhost:8080/health
http://localhost:5001/health
http://localhost:5002/health
http://localhost:5003/health
http://localhost:3000
```

---

## Project Structure

```
e02-mid-project-148/
├── README.md
├── GETTING_STARTED.md
├── docker-compose.yml
├── .env.example
├── docs/
│   ├── analysis-and-design.md
│   ├── analysis-and-design-ddd.md
│   ├── architecture.md
│   └── api-specs/
│       ├── repo-fetcher-service.yaml
│       ├── analyzer-service.yaml
│       └── report-store-service.yaml
├── frontend/
├── gateway/
└── services/
    ├── repo-fetcher-service/
    ├── analyzer-service/
    └── report-store-service/
```

---

## Recommended Workflow

### 1. Configure

- Copy `.env.example` to `.env`
- Fill in `GITHUB_TOKEN` if you want higher GitHub API limits
- Fill in `OPENROUTER_API_KEY` if you want OpenRouter-backed scoring (recommended)
- Optionally fill in `GEMINI_API_KEY` as an extra fallback provider

### 2. Run

- Start everything with `docker compose up --build`
- Use `docker compose ps` to confirm containers are healthy
- Use service names, not `localhost`, for internal calls

### 3. Review the Output

- Open the frontend on port `3000`
- Submit a public GitHub repo URL
- Check the total score and **Detailed score breakdown**
- Confirm each contribution follows `round(raw * weight)`
- Use **Raw / Weight / Contribution** fields to interpret each criterion step by step
- Review report history and expand each report card for detailed score and review data
- Check the analyze performance panel for fetch/analyze latency metrics

---

## Common Commands

```bash
docker compose up --build
docker compose ps
docker compose logs -f gateway
docker compose logs -f analyzer-service
docker compose down
```

---

## Notes
- The analyzer always computes the score with heuristics. OpenRouter and Gemini are only used for insight enrichment; if both are unavailable, the heuristic report is still returned with the same output schema (`overall_score`, `breakdown`, `recommendations`, and `fallback_reason`).

### Breakdown Field Meanings

- `Raw`: criterion score before weighting, from `0` to `100`.
- `Weight`: rubric percentage of that criterion.
- `Contribution`: weighted points for that criterion, computed as `round(raw * weight)`.

Final score formula:

- `total_score = round(doc_raw * 0.25) + round(eng_raw * 0.35) + round(activity_raw * 0.20) + round(maint_raw * 0.20)`

### How The Criteria Are Scored

- **Heuristic mode**: uses fixed repository signals such as README length, LICENSE, tests, CI, Dockerfile, commits, contributors, open issues, and pull requests.
- **AI provider mode (OpenRouter/Gemini)**: reads the heuristic result plus the repository snapshot and returns insight, risks, and recommendations.
- Both modes share the same final rubric weights: documentation `25%`, engineering `35%`, activity `20%`, maintainability `20%`.
- The UI always shows raw score, weight, and contribution so you can see how the final score is formed.

---

## Reliability and Observability Checklist

Use this lightweight checklist to align with architecture topics 8-9 without overengineering:

- Configure timeouts for outbound HTTP calls (GitHub API, OpenRouter/Gemini API, inter-service calls).
- Retry only transient failures (`429`, `5xx`, connection resets) with a small retry budget.
- Keep retries idempotent to avoid duplicate writes.
- Log with a request identifier propagated from gateway to downstream services.
- Track basic metrics per service: request count, latency, and error rate.
- Keep `GET /health` healthy and fast for all services.
