# Analysis and Design — Business Process Automation Solution

> **Goal**: Analyze a specific business process and design a service-oriented automation solution (SOA/Microservices).
> Scope: 4–6 week assignment — focus on **one business process**, not an entire system.

**References:**
1. *Service-Oriented Architecture: Analysis and Design for Services and Microservices* — Thomas Erl (2nd Edition)
2. *Microservices Patterns: With Examples in Java* — Chris Richardson
3. *Bài tập — Phát triển phần mềm hướng dịch vụ* — Hung Dang

---

## Part 1 — Analysis Preparation

### 1.1 Business Process Definition

**Domain**: Developer tools and code quality automation

**Business Process**: A user submits a public GitHub repository URL and receives a structured review report that summarizes repo metadata, delivery signals, activity, deterministic scores, and AI-backed insight.

**Actors**: Repository owner, reviewer, frontend user, API Gateway, repo fetcher service, analyzer service, report store service, GitHub API, OpenRouter API, Gemini API (fallback)

**Scope**: Public GitHub repositories only; the system inspects metadata and structure, reviews the snapshot, persists reports, and displays historical runs with detailed drill-down.

**Process Diagram:**

```mermaid
flowchart LR
    U[User submits repo URL] --> FE[Frontend]
    FE --> GW[Gateway validates request]
    GW --> RF[repo-fetcher-service inspects repository]
    RF --> GH[GitHub API]
    RF --> GW
    GW --> AN[analyzer-service scores snapshot]
    AN --> OR[OpenRouter API optional]
    AN --> GM[Gemini API fallback optional]
    AN --> GW
    GW --> RS[report-store-service saves report]
    RS --> GW
    GW --> FE
    FE --> OUT[Show score, insights, history detail, performance]
```

### 1.2 Existing Automation Systems

| System Name | Type | Current Role | Interaction Method |
|-------------|------|--------------|-------------------|
| GitHub API | External service | Repository metadata, commits, issues, PRs, languages | REST/HTTP |
| OpenRouter API | External AI service | Primary provider for natural-language review insights | REST/HTTP |
| Gemini API | External AI service | Optional fallback provider for review insights | REST/HTTP |
| None for internal automation | N/A | The review workflow is currently manual without this system | N/A |

### 1.3 Non-Functional Requirements

| Requirement | Description |
|-------------|-------------|
| Performance | A review request should complete in a single user action with intermediate progress visible in the dashboard. |
| Security | API keys must be provided through environment variables; the system only accepts public repositories. |
| Scalability | The gateway and services should remain stateless enough to scale horizontally; report history is persisted separately. |
| Availability | The heuristic engine always produces a score; if OpenRouter/Gemini are unavailable, the analyzer still returns the heuristic report without AI enrichment. |

---

## Part 2 — REST/Microservices Modeling

### 2.1 Decompose Business Process & 2.2 Filter Unsuitable Actions

| # | Action | Actor | Description |
|---|--------|-------|-------------|
| 1 | Enter repo URL | User | User submits a public GitHub repository URL |
| 2 | Validate request | Gateway | Validate URL format and input payload |
| 3 | Fetch repo metadata | repo-fetcher-service | Read repo metadata, README, languages, commits, issues, PRs |
| 4 | Inspect repository structure | repo-fetcher-service | Capture top-level folders, file tree sample, CI and Docker signals |
| 5 | Generate review analysis | analyzer-service | Score the repo and produce strengths, risks, recommendations | 
| 6 | Persist report | report-store-service | Store snapshot and analysis for later history and detail inspection | 
| 7 | Review final report | User | Read score and recommendations in the dashboard | 

> The flow remains a single automated journey. The only manual step is the user providing the URL.

### 2.3 Entity Service Candidates

| Entity | Service Candidate | Agnostic Actions |
|--------|-------------------|------------------|
| Repository Snapshot | repo-fetcher-service | Validate repo URL, fetch repo metadata, fetch README, fetch languages, inspect tree |
| Review Report | report-store-service | Create report, list reports, get report detail, compare reports |

### 2.4 Task Service Candidate

| Non-agnostic Action | Task Service Candidate |
|---------------------|------------------------|
| Score repository quality from fetched signals | analyzer-service |
| Produce human-readable recommendations and risk summary | analyzer-service |
| Enrich heuristic findings with AI insight when providers are available | analyzer-service |

### 2.5 Identify Resources

| Entity / Process | Resource URI |
|------------------|--------------|
| Repository snapshot | `/repos/inspect` |
| Analysis run | `/analyze` |
| Report collection | `/reports` |
| Report detail | `/reports/{report_id}` |
| Report comparison | `/reports/compare` |

### 2.6 Associate Capabilities with Resources and Methods

| Service Candidate | Capability | Resource | HTTP Method |
|-------------------|------------|----------|-------------|
| repo-fetcher-service | Inspect public repository | `/repos/inspect` | POST |
| analyzer-service | Analyze repository snapshot and enrich heuristic score | `/analyze` | POST |
| analyzer-service | List analysis runs | `/analysis` | GET |
| report-store-service | Create report | `/reports` | POST |
| report-store-service | Read report history | `/reports` | GET |
| report-store-service | Compare reports | `/reports/compare` | GET |

### 2.7 Utility Service & Microservice Candidates

| Candidate | Type (Utility / Microservice) | Justification |
|-----------|-------------------------------|---------------|
| GitHub API integration | Utility | External data acquisition, reusable across repository inspection scenarios |
| OpenRouter/Gemini review engine | Utility | Cross-cutting AI insight capability layered on top of deterministic scoring |
| Report persistence | Microservice | Owns historical data and comparison logic independently |

### 2.8 Service Composition Candidates

Interaction diagram showing how Service Candidates collaborate to fulfill the business process.

```mermaid
sequenceDiagram
    participant Client
    participant Gateway
    participant ServiceA as Repo Fetcher
    participant ServiceB as Analyzer
    participant ServiceC as Report Store

    Client->>Gateway: Submit repository URL
    Gateway->>ServiceA: Inspect repository
    ServiceA-->>Gateway: Return snapshot
    Gateway->>ServiceB: Analyze snapshot
    ServiceB-->>Gateway: Return analysis
    Gateway->>ServiceC: Store report
    ServiceC-->>Gateway: Return saved report
    Gateway-->>Client: Return dashboard payload
```

---

## Part 3 — Service-Oriented Design

### 3.1 Uniform Contract Design

Service Contract specification for each service. Full OpenAPI specs:
- [`docs/api-specs/repo-fetcher-service.yaml`](api-specs/repo-fetcher-service.yaml)
- [`docs/api-specs/analyzer-service.yaml`](api-specs/analyzer-service.yaml)
- [`docs/api-specs/report-store-service.yaml`](api-specs/report-store-service.yaml)

**repo-fetcher-service:**

| Endpoint | Method | Media Type | Response Codes |
|----------|--------|------------|----------------|
| `/health` | GET | application/json | 200 |
| `/repos/inspect` | POST | application/json | 200, 400, 502 |

**analyzer-service:**

| Endpoint | Method | Media Type | Response Codes |
|----------|--------|------------|----------------|
| `/health` | GET | application/json | 200 |
| `/analyze` | POST | application/json | 200, 400, 502 |
| `/analysis` | GET | application/json | 200 |

**report-store-service:**

| Endpoint | Method | Media Type | Response Codes |
|----------|--------|------------|----------------|
| `/health` | GET | application/json | 200 |
| `/reports` | POST | application/json | 200, 400 |
| `/reports` | GET | application/json | 200 |
| `/reports/{report_id}` | GET | application/json | 200, 404 |
| `/reports/compare` | GET | application/json | 200, 404 |

### 3.2 Service Logic Design

Internal processing flow for each service.

**repo-fetcher-service:**

```mermaid
flowchart TD
    A[Receive inspect request] --> B{Validate URL}
    B -->|Valid| C[Check cache]
    C --> D{Cache hit?}
    D -->|Yes| E[Return cached snapshot]
    D -->|No| F[Call GitHub API]
    F --> G[Build snapshot]
    G --> H[(Save cache)]
    H --> I[Return snapshot]
    B -->|Invalid| J[Return 4xx Error]
```

**analyzer-service:**

```mermaid
flowchart TD
    A[Receive analysis request] --> B{Snapshot present?}
    B -->|No| C[Return 4xx Error]
    B -->|Yes| D[Run heuristic scoring]
    D --> E{OpenRouter or Gemini key configured?}
    E -->|Yes| F[Call AI provider API for insight]
    E -->|No| G[Skip AI enrichment]
    F --> H{Valid JSON?}
    H -->|Yes| I[(Save analysis run)]
    H -->|No| I
    G --> I
    I --> J[Return analysis]
```

**report-store-service:**

```mermaid
flowchart TD
    A[Receive report payload] --> B{Valid?}
    B -->|Yes| C[(Save report to PostgreSQL)]
    C --> D[Return persisted report]
    B -->|No| E[Return 4xx Error]
```
