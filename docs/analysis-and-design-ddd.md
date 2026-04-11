# Analysis and Design — Domain-Driven Design Approach

> Alternative to [`analysis-and-design.md`](analysis-and-design.md).
> Use this version if you want to explain the same system from a bounded-context perspective instead of a process-decomposition perspective.

**References:**
1. *Domain-Driven Design: Tackling Complexity in the Heart of Software* — Eric Evans
2. *Microservices Patterns: With Examples in Java* — Chris Richardson
3. *Bài tập — Phát triển phần mềm hướng dịch vụ* — Hung Dang

---

## Part 1 — Domain Discovery

### 1.1 Business Process Definition

**Domain**: Developer tooling and repository quality review

**Business Process**: A user submits a public GitHub repository URL, the system inspects the repository, analyzes quality signals, stores the report, and lets the user inspect historical runs in detail over time.

**Actors**: Frontend user, API Gateway, repo-fetcher-service, analyzer-service, report-store-service, GitHub API, OpenRouter API, Gemini API (fallback)

**Scope**: Public repositories only; the system captures metadata, structure, activity, analysis results, and historical reports.

**Process Diagram:**

```mermaid
flowchart LR
    U[User] --> G[Gateway]
    G --> R[repo-fetcher-service]
    G --> A[analyzer-service]
    G --> S[report-store-service]
    R --> GH[GitHub API]
    A --> AI[OpenRouter API]
    A --> GF[Gemini API fallback]
```

### 1.2 Existing Automation Systems

| System Name | Type | Current Role | Interaction Method |
|-------------|------|--------------|-------------------|
| GitHub API | External service | Repository metadata, README, tree, issues, commits, PRs | REST/HTTP |
| OpenRouter API | External service | Primary AI-backed review generation | REST/HTTP |
| Gemini API | External service | Optional fallback AI-backed review generation | REST/HTTP |
| Internal review workflow | Manual process | Replaced by this application | N/A |

### 1.3 Non-Functional Requirements

| Requirement | Description |
|-------------|-------------|
| Performance | A single review request should complete in one user action with visible feedback in the dashboard. |
| Security | Secrets must come from environment variables; the system only accepts public repositories. |
| Scalability | Services should stay stateless enough to scale independently; persistence is isolated per service. |
| Availability | The analyzer always returns deterministic heuristic scoring and uses OpenRouter/Gemini only to enrich the result when available. |

---

## Part 2 — Strategic Domain-Driven Design

### 2.1 Event Storming — Domain Events

| # | Domain Event | Triggered By | Description |
|---|-------------|--------------|-------------|
| 1 | RepoUrlSubmitted | User | A public GitHub repository URL is submitted. |
| 2 | RepositorySnapshotCollected | repo-fetcher-service | Repository metadata and structure are captured. |
| 3 | RepositoryAnalyzed | analyzer-service | The snapshot is scored and summarized. |
| 4 | ReportStored | report-store-service | The analysis result is persisted for later history and detailed inspection. |
| 5 | ReportsCompared | report-store-service | Two saved reports are compared for score and activity deltas. |

### 2.2 Commands and Actors

| Command | Actor | Triggers Event(s) |
|---------|-------|--------------------|
| SubmitRepoUrl | User | RepoUrlSubmitted |
| InspectRepository | Gateway / repo-fetcher-service | RepositorySnapshotCollected |
| AnalyzeSnapshot | Gateway / analyzer-service | RepositoryAnalyzed |
| StoreReport | Gateway / report-store-service | ReportStored |
| CompareReports | User / Gateway | ReportsCompared |

### 2.3 Aggregates

| Aggregate | Commands | Domain Events | Owned Data |
|-----------|----------|---------------|------------|
| RepositorySnapshot | InspectRepository | RepositorySnapshotCollected | repo metadata, README excerpt, tree sample, activity metrics |
| AnalysisRun | AnalyzeSnapshot | RepositoryAnalyzed | score, rubric version, strengths, risks, recommendations |
| Report | StoreReport, CompareReports | ReportStored, ReportsCompared | snapshot, analysis, timestamps, comparison history |

### 2.4 Bounded Contexts

| Bounded Context | Aggregates | Responsibility |
|-----------------|------------|----------------|
| Repository Inspection | RepositorySnapshot | Collect GitHub data and normalize it into a reusable snapshot. |
| Analysis | AnalysisRun | Apply deterministic review logic and enrich it with AI-backed insight when available. |
| Report History | Report | Persist final reports and inspect saved runs in detail. |

### 2.5 Context Map

```mermaid
graph LR
    GW[Gateway] --> RI[Repository Inspection]
    GW --> AN[Analysis]
    GW --> RH[Report History]
    RI --> GH[GitHub API]
    AN --> H[Heuristic scoring]
    H --> AI[OpenRouter API]
    H --> GF[Gemini API fallback]
```

| Upstream | Downstream | Relationship Type |
|----------|------------|-------------------|
| Repository Inspection | Analysis | Published Language / OHS |
| Analysis | Report History | Customer/Supplier |
| Gateway | All contexts | Orchestrator / Facade |

---

## Part 3 — Service-Oriented Design

### 3.1 Uniform Contract Design

Full OpenAPI specs:
- [`docs/api-specs/repo-fetcher-service.yaml`](api-specs/repo-fetcher-service.yaml)
- [`docs/api-specs/analyzer-service.yaml`](api-specs/analyzer-service.yaml)
- [`docs/api-specs/report-store-service.yaml`](api-specs/report-store-service.yaml)

**repo-fetcher-service**

| Endpoint | Method | Media Type | Response Codes |
|----------|--------|------------|----------------|
| `/health` | GET | application/json | 200 |
| `/repos/inspect` | POST | application/json | 200, 400, 502 |

**analyzer-service**

| Endpoint | Method | Media Type | Response Codes |
|----------|--------|------------|----------------|
| `/health` | GET | application/json | 200 |
| `/analyze` | POST | application/json | 200, 400, 502 |
| `/analysis` | GET | application/json | 200 |

**report-store-service**

| Endpoint | Method | Media Type | Response Codes |
|----------|--------|------------|----------------|
| `/health` | GET | application/json | 200 |
| `/reports` | POST | application/json | 200, 400 |
| `/reports` | GET | application/json | 200 |
| `/reports/{report_id}` | GET | application/json | 200, 404 |
| `/reports/compare` | GET | application/json | 200, 404 |

### 3.2 Service Logic Design

**repo-fetcher-service**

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

**analyzer-service**

```mermaid
flowchart TD
    A[Receive analysis request] --> B{Snapshot present?}
    B -->|No| C[Return 4xx Error]
    B -->|Yes| D[Run heuristic scoring]
    D --> E{OpenRouter or Gemini available?}
    E -->|Yes| F[Call AI provider API for insight]
    E -->|No| G[Skip AI enrichment]
    F --> H{Valid JSON?}
    H -->|Yes| I[(Save analysis run)]
    H -->|No| I
    G --> I
    I --> J[Return analysis]
```

**report-store-service**

```mermaid
flowchart TD
    A[Receive report payload] --> B{Valid?}
    B -->|Yes| C[(Save report to PostgreSQL)]
    C --> D[Return persisted report]
    B -->|No| E[Return 4xx Error]
```
