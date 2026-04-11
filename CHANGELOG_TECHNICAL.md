# Technical Changelog (Narrative + Commit Evidence)

Scope:
- Branch: main
- Range: Initial commit -> current main
- Rule: only versions with code/runtime/config changes are listed as primary milestones.
- Markdown-only commits are listed separately for traceability.

Current architecture statement:
- The system now uses heuristic-first scoring for numeric outputs (`overall_score`, `breakdown`).
- AI providers are used for insight enrichment only (`summary`, `strengths`, `risks`, `recommendations`).
- If providers fail or hit limits, scoring still works via heuristics.

## Milestone 1 - AI-centric pipeline baseline
Date range: 2026-04-03 -> 2026-04-08  
Commits: b0078ab, 1d50b24

Story question:
- Can we build a complete end-to-end system where user submits URL and AI-driven analyzer returns review output?

Problem:
- No working system at the beginning.

Added:
- Full microservice implementation (gateway, repo fetcher, analyzer, report store, frontend).
- Runtime wiring and service contracts.

Changed:
- Replaced placeholder service names with real domain services.

Removed:
- Legacy placeholder service files/specs (`service-a`, `service-b`).

Outcome:
- First working flow: submit repo URL, fetch snapshot, analyze, persist report.

---

## Milestone 2 - Criteria upgrade v1 (score explainability)
Date: 2026-04-09  
Commits: dcbfa5f, 356bcd7

Story question:
- How do we make score interpretation explicit and consistent?

Problem:
- Users could see output but lacked transparent criterion-level explanation.

Added:
- Detailed score breakdown UI.

Changed:
- Analyzer and frontend alignment for score semantics.

Removed:
- N/A.

Outcome:
- Score became easier to audit (criterion-level visibility).

---

## Milestone 3 - Advanced AI calling path (first attempt) + rate-limit pressure
Date: 2026-04-10  
Commit: 2cabed4

Story question:
- How do we improve AI call quality/reliability under practical limits?

Problem:
- AI call reliability and provider constraints (including rate-limit pressure) impacted analysis quality/latency.

Added:
- Advanced prompting helper module.
- Analyzer cache module.

Changed:
- Analyzer flow to better orchestrate provider interactions and response handling.

Removed:
- N/A.

Outcome:
- Better call control and lower repeated-call pressure, but provider-limit risk still existed.

---

## Milestone 4 - Criteria upgrade v2 + provider configuration hardening
Date: 2026-04-10  
Commit: 3737666 (plus runtime config updates in nearby code commits)

Story question:
- How do we keep improving rubric while dealing with provider availability/rate limits?

Problem:
- Criteria were improving, but provider availability still needed stronger operational setup.

Added:
- OpenRouter-focused runtime configuration in environment template/docs.

Changed:
- Provider setup path for more stable operation.

Removed:
- N/A.

Outcome:
- More robust provider configuration, but architecture was still in transition.

---

## Milestone 5 - Advanced prompting + criteria upgrade v3 + heuristic fallback stabilization
Date: 2026-04-11  
Commits: 61d8441, ce54d59

Story question:
- How do we stop score quality from depending on provider health and rate limits?

Problem:
- Even with better prompting/config, provider path could still bottleneck under rate limits and transient failures.

Added:
- Resilient provider fallback logic.
- Richer repository signals (ratios/trends/process metrics) and performance telemetry.
- Frontend history detail cards and performance tables.

Changed:
- Finalized heuristic-first scoring architecture.
- Repositioned AI role to insight enrichment instead of numeric score ownership.

Removed:
- Compare panel in frontend (replaced by per-report detail expansion).

Outcome:
- Current stable model: deterministic score + AI insights; better reliability under provider issues.

---

## Milestone 6 - Merge synchronization across remotes
Date: 2026-04-11  
Commit: bbc32dc

Story question:
- How do we keep both repositories in sync after parallel history movement?

Problem:
- Remote `hung/main` diverged and blocked direct push.

Added:
- N/A.

Changed:
- Merged remote-tracking history to unify branch head.

Removed:
- N/A.

Outcome:
- `origin/main` and `hung/main` aligned on the same latest commit.

---

## Milestone 7 - Database migration (SQLite -> PostgreSQL)
Date: 2026-04-11

Story question:
- How do we make persistence more production-ready and consistent across services?

Problem:
- SQLite was simple for local demos but limited for concurrent multi-service workloads and shared runtime environments.

Added:
- PostgreSQL service in Docker Compose.
- Database initialization script for service databases.
- PostgreSQL driver dependency in backend services.

Changed:
- Repository cache storage moved to PostgreSQL.
- Analyzer run storage moved to PostgreSQL.
- Report storage moved to PostgreSQL.
- Analyzer cache backend moved from file-based SQLite to PostgreSQL table.
- Environment templates and architecture docs updated to PostgreSQL-based deployment.

Removed:
- SQLite-only runtime assumptions in service storage layers and configuration guidance.

Outcome:
- End-to-end analyze flow now runs with PostgreSQL-backed persistence for all services.

---

## Excluded (Markdown-only) Versions
These commits were intentionally excluded from version sections because they only changed .md files:

- 1a5b380 - Revise README with team info and environment variables
- 9e6f0e8 - Update README.md
- daee0e9 - Revise Getting Started documentation for clarity
- 53f6e53 - Refactor headings and streamline workflow instructions
- b5dbf47 - docs: clarify architecture decisions for topics 5-9
- 23a0c83 - Update README.md
- 77bf22e - Remove architecture choices section from README
- 1c5f1bf - docs: explain heuristic and gemini scoring criteria
- 1c5c685 - Update README.md
- 4ac6d96 - Remove Topic 5-9 Decision Summary from architecture.md
- ebb859d - Update action table by removing 'Suitable?' column
- 0f2ee5f - Update analysis-and-design.md

---

## Notes
- This file focuses on technical/system-impact versions, not documentation-only history.
- If needed, next step can split by service (frontend/gateway/repo-fetcher/analyzer/report-store) with per-version API/data-model deltas.
