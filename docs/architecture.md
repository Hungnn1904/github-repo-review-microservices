# System Architecture

> This document is completed **after** [Analysis and Design](analysis-and-design.md).
> Based on the Service Candidates and Non-Functional Requirements identified there, select appropriate architecture patterns and design the deployment architecture.

**References:**
1. *Service-Oriented Architecture: Analysis and Design for Services and Microservices* — Thomas Erl (2nd Edition)
2. *Microservices Patterns: With Examples in Java* — Chris Richardson
3. *Bài tập — Phát triển phần mềm hướng dịch vụ* — Hung Dang (available in Vietnamese)

---

## 1. Pattern Selection

Select patterns based on business/technical justifications from your analysis.

| Pattern | Selected? | Business/Technical Justification |
|---------|-----------|----------------------------------|
| API Gateway | Yes | Single public entry point that orchestrates fetch, analyze, and store steps. |
| Database per Service | Yes | repo-fetcher-service caches snapshots, analyzer-service stores analysis runs, report-store-service stores reports. |
| Shared Database | No | Each service owns its own data to reduce coupling and preserve autonomy. |
| Saga | No | The flow is linear and can be completed synchronously without long-lived distributed transactions. |
| Event-driven / Message Queue | No | Not required for the current single-flow assignment scope. |
| CQRS | No | The system does not need a separate read model beyond report history. |
| Circuit Breaker | Optional (Recommended) | Useful when GitHub or Gemini becomes unstable; pair with timeout and retry to avoid cascading failures. |
| Service Registry / Discovery | No | Docker Compose service DNS is enough for local deployment; Consul/Eureka is unnecessary complexity for this scope. |
| Other: Backend for Frontend | Yes | The gateway also serves as the orchestration façade for the dashboard. |

> Reference: *Microservices Patterns* — Chris Richardson, chapters on decomposition, data management, and communication patterns.

---

## 2. System Components

| Component     | Responsibility | Tech Stack      | Host Port | Container Port |
|---------------|----------------|-----------------|-----------|----------------|
| **Frontend**  | Dashboard, report history, score visualization | HTML/CSS/JavaScript + Nginx | 3000 | 3000 |
| **Gateway**   | Orchestrates the analysis flow and proxies report queries | FastAPI | 8080 | 8000 |
| **repo-fetcher-service** | Inspects public GitHub repositories | FastAPI + httpx | 5001 | 5000 |
| **analyzer-service** | Scores snapshots and generates recommendations | FastAPI + httpx | 5002 | 5000 |
| **report-store-service** | Persists reports and handles comparisons | FastAPI + SQLite | 5003 | 5000 |
| **Database A** | Cache storage for repository snapshots | SQLite | local |
| **Database B** | Analysis run log | SQLite | local |
| **Database C** | Report history store | SQLite | local |

---

## 3. Communication

### Inter-service Communication Matrix

| From → To     | repo-fetcher-service | analyzer-service | report-store-service | Gateway | Database |
|---------------|-----------|-----------|-----------|---------|----------|
| **Frontend**  |           |           |           | Yes | No |
| **Gateway**   | Yes | Yes | Yes |           | No |
| **repo-fetcher-service** |           |           |           | No | Yes |
| **analyzer-service** |           |           |           | No | Yes |
| **report-store-service** |           |           |           | No | Yes |

---

## 4. Architecture Diagram

> Place diagrams in `docs/asset/` and reference here.

```mermaid
graph LR
    U[User] --> FE[Frontend]
    FE --> GW[API Gateway]
    GW --> SA[repo-fetcher-service]
    GW --> SB[analyzer-service]
    GW --> SC[report-store-service]
    SA --> DB1[(Database A)]
    SB --> DB2[(Database B)]
    SC --> DB3[(Database C)]
```

---

## 5. Deployment

- All services containerized with Docker
- Orchestrated via Docker Compose
- Single command: `docker compose up --build`
- External API keys are injected via environment variables

---

## 6. Topic 5-9 Decision Summary

This section maps directly to assignment topics 5-9 and clarifies what is currently used vs. what should be implemented next.

| Topic | Decision | Rationale for This Repository |
|------|----------|-------------------------------|
| 5. Service Gateway & Discovery | Use API Gateway, skip dedicated discovery | Gateway is already the single entry point. Docker Compose DNS (`service-name:port`) is enough for local deployment. |
| 6. Communication Styles | Keep synchronous REST for now | Current orchestration flow is request/response and fits REST well. gRPC and async messaging are optional future enhancements. |
| 6. Idempotency | Add idempotency for report creation | Prevent duplicate report creation when clients retry on timeout/network errors. |
| 7. Transactional Messaging & Saga | Not selected in current phase | The workflow is short, linear, and does not require long-running distributed transactions. |
| 8. Circuit Breaker & Reliability | Implement timeout + retry first, then simple circuit breaker/fallback | External dependencies (GitHub/Gemini) are the highest reliability risk. |
| 9. Observability & Tracing | Implement structured logs + metrics now; distributed tracing later | Logs/metrics provide fast operational value with low implementation overhead for assignment scope. |

### 6.1 Recommended Incremental Implementation

1. Add standard timeout settings for all inter-service and external HTTP calls.
2. Add bounded retry policy for transient failures (network, 429, 5xx).
3. Add idempotency key handling on report-creation flow.
4. Add structured logs with `request_id` propagated by gateway.
5. Add baseline metrics (request count, latency, error rate) per service.
6. Add a lightweight circuit-breaker/fallback path for external AI calls.
