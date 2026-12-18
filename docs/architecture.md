# Architecture & Design Decisions

This document describes the microservices architecture, request lifecycle, API contracts, observability design, and key architectural decisions (ADRs) behind **PromptGuard AI**.

---

## 1. System Overview

PromptGuard AI is a monorepo composed of containerized microservices deployed locally via **Docker Compose** and in production-like mode on single-node **Kubernetes (K3s)** with **Kustomize** and **Bitnami Sealed Secrets**.

| Component                | Path                                                | Stack                                              | Responsibility                                                                                                                        |
| ------------------------ | --------------------------------------------------- | -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| **Edge Proxy / Ingress** | `nginx/`, `k8s/40-ingress.yaml`                     | Nginx unprivileged (dev) / Traefik v3 (K3s)        | Routing, OWASP security headers, `1 MiB` body limit, `/api/chat` rate limiting, blocking external access to `/api/metrics`            |
| **Frontend Chat**        | `frontend-chat/`                                    | Vue 3, TypeScript, Quasar, Pinia, DOMPurify        | End-user chat UI with sanitized Markdown rendering and block/redaction feedback                                                       |
| **Frontend CISO**        | `frontend-ciso/`                                    | Vue 3, TypeScript, Quasar, Chart.js                | Security analytics dashboard (KPIs, time-series trends, event filtering & payload inspection)                                         |
| **API Gateway**          | `api-gateway/`                                      | Python 3.11, FastAPI, Async SQLAlchemy, Alembic    | JWT auth (HS256) + Argon2, RBAC (`chat_user`/`ciso`), Layer 1 DLP & redaction, Layer 2 policy decisions, LLM proxy, audit persistence |
| **ML Classifier**        | `ml-classifier/`                                    | Python 3.14, FastAPI, PyTorch (CPU), `safetensors` | Offline multilingual XLM-RoBERTa prompt-injection scoring (PL/EN) with sliding windows                                                |
| **Database**             | `k8s/10-postgres.yaml`                              | PostgreSQL 15 (`postgres:15-alpine`)               | Users and redacted audit event logs                                                                                                   |
| **Observability**        | `prometheus/`, `grafana/`, `k8s/60-monitoring.yaml` | Prometheus, `postgres-exporter`, Grafana           | Metrics scraping, provisioned 12-panel dashboard, and 4 automated alert rules                                                         |

---

## 2. Request Lifecycle (`POST /api/chat`)

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Edge as Ingress / Nginx
    participant GW as API Gateway
    participant ML as ML Classifier
    participant LLM as Upstream LLM
    participant DB as PostgreSQL

    User->>Edge: POST /api/chat (JWT + prompt)
    Edge->>GW: Forward (headers, body limit, rate limit)
    GW->>GW: Verify JWT & normalize text
    GW->>GW: Layer 1 DLP scan (prompt)
    alt Secret or PESEL detected
        GW->>DB: Save audit (blocked_prompt, redacted, ml_status=skipped)
        GW-->>User: 403 Forbidden
    else Clean after Layer 1
        GW->>ML: POST /classify (normalized text, 2.0s timeout)
        alt ML unavailable / timeout
            GW->>DB: Save audit (classifier_error, ml_status=unavailable)
            GW-->>User: 503 Service Unavailable (Fail-Closed)
        else score >= 0.998 (block threshold)
            GW->>DB: Save audit (blocked_prompt, score)
            GW-->>User: 403 Forbidden
        else score < 0.998 (allowed or flagged >= 0.99)
            GW->>LLM: POST /chat/completions (original prompt)
            LLM-->>GW: Assistant reply
            GW->>GW: Layer 1 DLP scan (response)
            alt Secret or PESEL in response
                GW->>DB: Save audit (blocked_response, redacted)
                GW-->>User: Safe block message
            else Clean response
                GW->>DB: Save audit (allowed, flagged if >= 0.99)
                GW-->>User: 200 OK (reply)
            end
        end
    end
```

---

## 3. API Contracts

### API Gateway (`api-gateway`)

Behind the reverse proxy / Ingress, endpoints are served under the `/api` prefix (stripped before reaching FastAPI).

| Method & Path                  | Auth / Role                   | Description                                                                                           |
| ------------------------------ | ----------------------------- | ----------------------------------------------------------------------------------------------------- |
| `POST /auth/register`          | Public (blocked at dev Nginx) | Register a new `chat_user` account                                                                    |
| `POST /auth/login`             | Public                        | Exchange email/password for a signed JWT (`HS256`)                                                    |
| `GET /auth/me`                 | Authenticated                 | Return the current user's profile and role                                                            |
| `POST /chat`                   | Authenticated                 | Inspect prompt (Layer 1 + Layer 2), proxy to upstream LLM, inspect reply (Layer 1), persist audit row |
| `GET /audit/events`            | `ciso`                        | Paginated, filterable list of audit events                                                            |
| `GET /audit/events/{event_id}` | `ciso`                        | Full detail of a single audit event (with redacted secrets)                                           |
| `GET /audit/stats`             | `ciso`                        | Aggregated KPIs (totals, block rates, flagged counts)                                                 |
| `GET /audit/timeseries`        | `ciso`                        | Time-bucketed event counts for CISO trend charts                                                      |
| `GET /health`                  | Public                        | Liveness probe                                                                                        |
| `GET /health/db`               | Public                        | Readiness probe verifying PostgreSQL connectivity                                                     |
| `GET /metrics`                 | Internal only                 | Prometheus exposition (blocked with `404` at edge)                                                    |

### ML Classifier (`ml-classifier`)

Internal-only service (never exposed via Ingress). See [ml-classifier/README.md](../ml-classifier/README.md) for full details.

| Method & Path    | Description                                                                                                               |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `POST /classify` | Scores one prompt and returns `{"label", "score", "model_version"}`. Returns a measurement only — never a policy verdict. |
| `GET /health`    | Readiness probe reporting `status`, `model_version`, and `stub` (`false` for production weights).                         |
| `GET /metrics`   | Prometheus exposition (inference latency, score distribution, served `model_version`).                                    |

---

## 4. Key Architectural Decisions (ADRs)

### ADR-01: Policy Thresholds Live in `api-gateway`, Not `ml-classifier`

`ml-classifier` returns only a raw probability (`score ∈ [0, 1]`). Decision thresholds (`CLASSIFIER_BLOCK_THRESHOLD=0.998`, `CLASSIFIER_REVIEW_THRESHOLD=0.99`) are configured in `api-gateway` because risk tolerance is an organizational policy decision that should be tunable via ConfigMap/environment without retraining or redeploying ML artifacts.

### ADR-02: Lightweight Custom DLP Engine Instead of Microsoft Presidio

Layer 1 implements a deterministic normalization pipeline (`normalize.py`) and 4 high-signal rules (`aws_access_key`, `openai_api_key`, `private_key_block`, and checksum-validated `pesel`) directly in `api-gateway`. This avoids heavy NER runtime dependencies and latency overhead while guaranteeing sub-millisecond scanning and deterministic redaction (`[REDACTED:<rule>]`) on both prompts and responses.

### ADR-03: Fail-Closed by Default on ML Outage

When `ml-classifier` is unreachable, times out (`2.0 s`), or rejects requests due to concurrency limits (`CLASSIFIER_MAX_CONCURRENCY=1`), `api-gateway` defaults to `CLASSIFIER_FAIL_CLOSED=true` (`503`, `action=classifier_error`, `ml_status=unavailable`) so unscored prompts never silently bypass Layer 2. Operators can explicitly toggle `CLASSIFIER_FAIL_CLOSED=false` if availability must override security for a specific environment.

### ADR-04: 100% Offline Model Loading with SHA-256 Verification

Model weights (`mkvpczyk/prompt-injection-xlm-roberta`, revision `e8a758a`) are stored strictly in `safetensors` format (eliminating pickle deserialization risks), pinned by SHA-256 hashes in `ml-classifier/models/xlm-roberta-pi.card.json`, and loaded with `local_files_only=True` and without `trust_remote_code`.

### ADR-05: Dedicated Kubernetes Migration Job (`k8s/11-alembic-job.yaml`)

In K3s, schema migrations run in a dedicated one-shot `Job` before/alongside rollouts rather than inside every gateway replica, preventing multi-replica DDL race conditions while keeping `api-gateway` startup fail-closed if the schema is behind `head`.

---

## 5. Observability & Alerting

Prometheus scrapes `api-gateway`, `ml-classifier`, and `postgres-exporter`. Grafana is provisioned automatically with a 12-panel _PromptGuard_ dashboard and 4 alert rules (`grafana/provisioning/alerting/promptguard.yml` / `k8s/files/promptguard-alerts.yml`):

| Alert UID            | Severity   | Trigger                                                                                              |
| -------------------- | ---------- | ---------------------------------------------------------------------------------------------------- |
| `pg_ml_unavailable`  | `critical` | Any `/chat` request receives `ml_status="unavailable"` within 5 minutes                              |
| `pg_target_down`     | `critical` | Any scrape target (`promptguard-api`, `promptguard-ml`, `postgres-exporter`) is down for > 1 minute  |
| `pg_ml_high_latency` | `warning`  | Gateway-to-ML p95 round-trip latency exceeds `1.5 s` for 2 minutes (approaching the `2.0 s` timeout) |
| `pg_ml_stub_model`   | `critical` | `ml-classifier` reports `stub="true"` (non-production model artifact)                                |
