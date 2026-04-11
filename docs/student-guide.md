# Microservices Assignment — Student Guide

> Practical checklist for working in this repository.

---

## Quick Start

1. Clone the repository.
2. Create `.env` from `.env.example`.
3. Run `docker compose up --build`.
4. Open the frontend at `http://localhost:3000`.

---

## What to Build

This project centers on one business flow:

1. The user submits a public GitHub repository URL.
2. The gateway calls `repo-fetcher-service`.
3. The gateway calls `analyzer-service`.
4. The gateway stores the result in `report-store-service`.
5. The frontend shows total score, detailed score breakdown, rubric reference, report history with expandable detail cards, and analyze performance metrics.

---

## Development Workflow

### Phase 1 — Analysis & Design

- Read [`GETTING_STARTED.md`](../GETTING_STARTED.md)
- Complete either [`docs/analysis-and-design.md`](analysis-and-design.md) or [`docs/analysis-and-design-ddd.md`](analysis-and-design-ddd.md)
- Fill in [`docs/architecture.md`](architecture.md)

### Phase 2 — Implementation

- Implement `GET /health` first in every service
- Keep OpenAPI specs in `docs/api-specs/` aligned with the code
- Use Docker Compose service names, not `localhost`, for internal calls
- Update each service `readme.md` when behavior changes

### Phase 3 — Finalization

- Verify `docker compose up --build` works end to end
- Check the frontend flow with a real public GitHub repository
- Review report history detail cards and heuristic-first fallback behavior

---

## Submission Checklist

- [ ] `README.md` describes the actual system and services
- [ ] All services respond to `GET /health`
- [ ] OpenAPI specs match the implementation
- [ ] Architecture and analysis docs are completed
- [ ] Each service has its own `readme.md`
- [ ] The full stack starts with `docker compose up --build`

---

## Common Errors

| Error | Cause | Fix |
|-------|-------|-----|
| `Cannot connect to Docker daemon` | Docker Desktop is not running | Start Docker Desktop and wait for it to be ready |
| `port is already in use` | Another process is using the port | Stop the process or adjust `docker-compose.yml` |
| `GitHub rate limit exceeded` | No `GITHUB_TOKEN` or traffic is too high | Set `GITHUB_TOKEN` in `.env` |
| `AI provider unavailable` | OpenRouter/Gemini keys or models are not usable | Verify `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `GEMINI_API_KEY`, and `GEMINI_MODEL` |

---

## Score Reading Guide

When reading the **Detailed score breakdown** section:

- `Raw`: criterion score before weight (`0-100`).
- `Weight`: rubric percentage used by the system.
- `Contribution`: weighted points per criterion, computed as `round(raw * weight)`.

The final score is the sum of the four contribution values.

### Criteria Details

- **Documentation**: heuristic mode checks README presence and length, LICENSE, CONTRIBUTING, and changelog-like files; AI provider mode (OpenRouter/Gemini) adds nuance to the same signals.
- **Engineering**: heuristic mode checks tests, CI, Dockerfile, dependency manifests, `src/`, and multi-language signals; AI provider mode (OpenRouter/Gemini) adds delivery-readiness commentary.
- **Activity**: heuristic mode uses commits in the last 90 days, contributors, open PRs, watchers, and fork status; AI provider mode (OpenRouter/Gemini) adds contextual commentary.
- **Maintainability**: heuristic mode uses open issues, closed issues, issue resolution rate, SECURITY policy, README + LICENSE, and contributor count; AI provider mode (OpenRouter/Gemini) adds backlog and governance commentary.

Heuristic is rule-based and deterministic. OpenRouter/Gemini AI output is prompt-based and only enriches the baseline result, so both are normalized into the same output structure.

---

## Useful Commands

```bash
docker compose up --build
docker compose ps
docker compose logs -f gateway
docker compose logs -f analyzer-service
docker compose down
```

---

## References

- [README.md](../README.md)
- [GETTING_STARTED.md](../GETTING_STARTED.md)
- [Docker Compose Docs](https://docs.docker.com/compose/)
- [OpenAPI 3.0 Specification](https://swagger.io/specification/)
