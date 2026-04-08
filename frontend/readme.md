# Frontend

## Overview

The frontend is a static dashboard for submitting a GitHub repo URL, viewing the latest review, and comparing historical reports.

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
