# Technical Changelog (Code-impact Versions)

Scope:
- Branch: main
- Range: Initial commit -> HEAD (61d8441)
- Rule: Includes only versions that changed system/runtime/config files.
- Excludes markdown-only commits.

## Version 0.0.0 - Bootstrap
Date: 2026-04-03  
Commit: b0078ab  
Title: Initial commit

Question this version answered:
- What is the minimum baseline structure for a microservices assignment repository?

Problem addressed:
- No project skeleton, no service boundaries, no runtime wiring.

Added:
- Initial repository structure, Docker Compose, service placeholders, frontend/gateway placeholders.
- Initial OpenAPI stubs and setup scripts.

Changed:
- N/A (first version).

Removed:
- N/A.

Impact:
- Created a runnable baseline and directory contract for later implementation.

---

## Version 0.1.0 - Service Naming Refactor + Real Implementation Seed
Date: 2026-04-08  
Commit: 1d50b24  
Title: Refine docs and service naming

Question this version answered:
- How do we move from generic service-a/service-b placeholders to real domain services with executable code?

Problem addressed:
- Placeholder services did not represent the intended business flow.
- Missing executable code paths for frontend, gateway, and backend services.

Added:
- Real services: analyzer-service, repo-fetcher-service, report-store-service.
- Executable code files for frontend, gateway, and all backend services.
- New OpenAPI specs for the renamed services.

Changed:
- Environment and compose wiring to align with renamed services.
- Dockerfiles and project wiring across stack.

Removed:
- Old placeholder service definitions and legacy API spec files (service-a/service-b).

Impact:
- Converted skeleton to a real microservice architecture with clear responsibilities.

---

## Version 0.2.0 - Frontend Detailed Score Breakdown
Date: 2026-04-09  
Commit: dcbfa5f  
Title: feat(frontend): add detailed score breakdown and update docs

Question this version answered:
- How can users understand why a repository got its final score?

Problem addressed:
- UI showed score output with limited transparency.

Added:
- Detailed score breakdown UI in frontend.

Changed:
- Frontend rendering flow and presentation style for scoring details.

Removed:
- N/A.

Impact:
- Improved explainability for score interpretation at UI layer.

---

## Version 0.2.1 - Scoring Consistency Alignment
Date: 2026-04-09  
Commit: 356bcd7  
Title: Align scoring logic and docs consistency

Question this version answered:
- How do we ensure scoring display in frontend matches analyzer logic?

Problem addressed:
- Potential drift between computed score details and frontend display semantics.

Added:
- N/A (focused consistency update).

Changed:
- Analyzer scoring behavior and frontend score rendering alignment.

Removed:
- N/A.

Impact:
- Reduced mismatch risk between backend scoring output and UI interpretation.

---

## Version 0.3.0 - Analyzer Reliability + Prompting + Cache
Date: 2026-04-10  
Commit: 2cabed4  
Title: feat: improve analyzer scoring flow and align docs

Question this version answered:
- How do we make analysis more robust and cost/performance aware while preserving output stability?

Problem addressed:
- Analyzer lacked advanced prompt orchestration and cache layer.
- Need better resilience and consistency for repeated analyses.

Added:
- Analyzer prompt helper module.
- Analyzer cache module.
- Runtime/env knobs supporting analyzer behavior.

Changed:
- Main analyzer scoring flow.
- Report store persistence behavior (storage adjustments).

Removed:
- N/A.

Impact:
- Better reliability and repeat-run efficiency in analysis pipeline.

---

## Version 0.3.1 - Provider Configuration Expansion
Date: 2026-04-10  
Commit: 3737666  
Title: docs: add OpenRouter option across guides

Question this version answered:
- How is provider configuration standardized for deployments?

Problem addressed:
- Environment defaults/config needed provider option coverage.

Added:
- OpenRouter-related environment settings in runtime config template.

Changed:
- .env example to support provider selection path.

Removed:
- N/A.

Impact:
- Improved operator readiness for OpenRouter-based runs.

---

## Version 0.4.0 - OpenRouter Priority + Resilient Fallback
Date: 2026-04-11  
Commit: 61d8441  
Title: feat: prioritize OpenRouter with resilient AI fallback

Question this version answered:
- How should provider priority and fallback be handled to keep analysis available under API failures?

Problem addressed:
- Provider path needed clear priority and stronger fallback behavior.

Added:
- Resilient fallback branches in analyzer provider orchestration.

Changed:
- Analyzer provider selection and error-path handling logic.

Removed:
- N/A.

Impact:
- Higher analysis availability and more predictable behavior under provider instability.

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
