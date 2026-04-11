# Frontend

## Overview

The frontend is a static dashboard for submitting a GitHub repo URL, viewing the latest review, and drilling into historical reports.

Main output blocks:

- **Latest score**: overall score and score band.
- **Detailed score breakdown**: per-criterion points produced by the heuristic engine and shown as weighted contributions.
- **Scoring rubric reference**: rubric percentages for documentation, engineering, activity, and maintainability.
- **AI insights / history details**: qualitative findings, provider metadata, cache status, and expandable report detail cards.
- **Analyze performance**: fetch latency and analyzer runtime metrics for each run.

## Tech Stack

| Component | Choice |
|-----------|--------|
| Framework | Plain HTML/JavaScript |
| Styling | Custom CSS |
| Delivery | Nginx |

## Getting Started

```bash
docker compose up frontend --build
```

## Notes

- All API calls go through the API Gateway.
- The gateway URL is configured in `src/config.js`.
- Breakdown fields in UI: `Raw` = score before weight (`0-100`), `Weight` = rubric percent, `Contribution` = `round(raw * weight)`.
- The displayed total in breakdown is the sum of the 4 contribution values.

## Scoring Criteria

- **Heuristic**: deterministic rules based on README, LICENSE, tests, CI, Dockerfile, commits, contributors, open issues, closed issues, releases, watchers, forks, and open pull requests.
- **AI provider (OpenRouter/Gemini)**: prompt-based insight generation using the heuristic result and repository snapshot as evidence.
- Both modes use the same rubric weights: documentation `25%`, engineering `35%`, activity `20%`, maintainability `20%`.
