# Frontend

## Overview

The frontend is a static dashboard for submitting a GitHub repo URL, viewing the latest review, and comparing historical reports.

Main output blocks:

- **Latest score**: overall score and score band.
- **Detailed score breakdown**: per-criterion points that sum to total score.
- **Scoring rubric reference**: rubric percentages for documentation, engineering, activity, and maintainability.
- **AI insights / history / compare**: qualitative findings and historical comparisons.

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
- Breakdown fields in UI: `Raw` = score before weight (`0-100`), `Weight` = rubric percent, `Contribution` = weighted points added into total score.
