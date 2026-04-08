# Getting Started

This project is ready to run as a Docker Compose application. The main deliverable is documented in [`README.md`](README.md); use this file as the practical setup guide.

---

## Prerequisites

- [Docker Desktop](https://docs.docker.com/get-docker/) with Docker Compose
- [Git](https://git-scm.com/)
- Optional: a GitHub token and Gemini API key for richer analysis results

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
curl http://localhost:8080/health
curl http://localhost:5001/health
curl http://localhost:5002/health
curl http://localhost:5003/health
curl http://localhost:3000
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

### 1. Configure Environment

- Copy `.env.example` to `.env`
- Fill in `GITHUB_TOKEN` if you want higher GitHub API limits
- Fill in `GEMINI_API_KEY` if you want Gemini-backed scoring

### 2. Run the Stack

- Start everything with `docker compose up --build`
- Use `docker compose ps` to confirm containers are healthy
- Use service names, not `localhost`, for internal calls

### 3. Review the Output

- Open the frontend on port `3000`
- Submit a public GitHub repo URL
- Check the score, scoring criteria, report history, and comparison panel

### 4. Keep Docs in Sync

- Update [`docs/analysis-and-design.md`](docs/analysis-and-design.md) or [`docs/analysis-and-design-ddd.md`](docs/analysis-and-design-ddd.md)
- Update [`docs/architecture.md`](docs/architecture.md)
- Update each service `readme.md` if its behavior changes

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

- The gateway is the single public entry point.
- All services expose `GET /health`.
- The analyzer falls back to heuristic scoring if Gemini is unavailable.
- The project is designed to run inside Docker, not directly on the host.
