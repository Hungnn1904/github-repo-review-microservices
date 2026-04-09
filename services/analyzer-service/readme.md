# Repo Analyzer Service

## Overview

`analyzer-service` turns the repository snapshot into a review report.

It performs:
- heuristic scoring when no AI key is configured
- Gemini-backed analysis when `GEMINI_API_KEY` is available
- report logging for later review

The service always returns a consistent analysis schema, including:

- `overall_score`
- `breakdown` (`documentation`, `engineering`, `activity`, `maintainability`)
- `rubric_version` and `scoring_weights`
- `generated_by` (`gemini` or `heuristic`)
- `fallback_reason` (set when Gemini path is not used)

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

## Scoring Semantics

- The rubric uses weighted categories: documentation `25%`, engineering `35%`, activity `20%`, maintainability `20%`.
- `breakdown` values are raw criterion scores (`0-100`) before weighting.
- The service computes `overall_score` from weighted `breakdown` for consistency across heuristic and Gemini paths.
- Frontend displays each criterion contribution as `round(raw * weight)` and total as their sum.

## Heuristic vs Gemini

- **Heuristic mode**: score is computed from fixed rules over repository signals.
  - Documentation: README presence and length, LICENSE, CONTRIBUTING, CHANGELOG/changes.
  - Engineering: tests, CI, Dockerfile, dependency manifest, `src/`, multi-language signals.
  - Activity: commits in the last 90 days, contributors, open pull requests.
  - Maintainability: open issues, SECURITY policy, README + LICENSE, contributor count.
- **Gemini mode**: the service sends the repository snapshot and rubric prompt to Gemini, which returns a strict JSON review.
- Both modes normalize into the same schema so the frontend can render them identically.

## Running Locally

```bash
docker compose up analyzer-service --build
```



