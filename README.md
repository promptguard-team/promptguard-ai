# PromptGuard AI 🛡️

[![Proxy CI](https://github.com/promptguard-team/promptguard-ai/actions/workflows/proxy-ci.yml/badge.svg)](https://github.com/promptguard-team/promptguard-ai/actions/workflows/proxy-ci.yml)
[![ML Classifier CI](https://github.com/promptguard-team/promptguard-ai/actions/workflows/ml-classifier-ci.yml/badge.svg)](https://github.com/promptguard-team/promptguard-ai/actions/workflows/ml-classifier-ci.yml)
[![Frontend Chat CI](https://github.com/promptguard-team/promptguard-ai/actions/workflows/frontend-chat-ci.yml/badge.svg)](https://github.com/promptguard-team/promptguard-ai/actions/workflows/frontend-chat-ci.yml)
[![Frontend CISO CI](https://github.com/promptguard-team/promptguard-ai/actions/workflows/frontend-ciso-ci.yml/badge.svg)](https://github.com/promptguard-team/promptguard-ai/actions/workflows/frontend-ciso-ci.yml)
[![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/License-PolyForm%20Noncommercial%201.0.0-blue.svg)](LICENSE)

**PromptGuard AI** is a self-hosted **AI TRiSM** (AI Trust, Risk and Security Management) **security proxy gateway** for Large Language Models. It sits between end users and any OpenAI-compatible LLM API to inspect prompts and responses in real time, block attacks and secret leaks, and give security teams full audit visibility.

---

## Why PromptGuard AI?

Organizations adopting LLMs face two immediate security risks highlighted in the [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/):

1. **Prompt Injection & Jailbreaking** — malicious instructions typed directly into chat or hidden inside pasted documents to override system rules.
2. **Sensitive Data & Secret Leakage** — employees accidentally pasting API keys, private keys, or national IDs (PESEL), or the model echoing sensitive data back in responses.

PromptGuard AI enforces **defense-in-depth** at the gateway boundary without modifying the upstream LLM:

- **Layer 1 — Deterministic DLP & Normalization:** Strips zero-width characters, collapses spaced-out tokens, and normalizes Cyrillic homoglyphs before scanning both prompts and LLM responses for AWS keys, OpenAI keys, private key blocks, and checksum-validated PESEL numbers. Matched secrets are redacted (`[REDACTED:<rule>]`) before reaching audit storage.
- **Layer 2 — Offline ML Prompt-Injection Classifier:** A fine-tuned multilingual **XLM-RoBERTa** model (Polish & English) scores prompt intent (`0.0–1.0`) using sliding windows and SHA-256-verified `safetensors` weights loaded 100% offline.
- **Fail-Closed by Default:** If the ML classifier is unavailable, timed out, or overloaded, requests fail closed (`503`) and never reach the upstream LLM (`CLASSIFIER_FAIL_CLOSED=true`).
- **CISO Analytics & Audit Trail:** Every request, decision, score, and redacted payload is logged to PostgreSQL and exposed through a role-protected (`ciso`) dashboard with KPIs, time-series trends, and event inspection.
- **Hardened DevSecOps & K3s GitOps:** Non-root minimal containers, `cap_drop: ALL`, `read_only` root filesystems, Kubernetes `NetworkPolicy` isolation, Pod Security Admission, Bitnami Sealed Secrets, Trivy/Bandit/detect-secrets CI gates, and Prometheus + Grafana observability with automated alerting.

---

## Architecture at a Glance

```mermaid
flowchart LR
    User["End User / CISO"] --> Edge["Nginx (Dev) / Traefik Ingress (K3s)"]
    Edge --> ChatUI["Frontend Chat<br/>Vue 3 + Quasar"]
    Edge --> CisoUI["Frontend CISO<br/>Vue 3 + Chart.js"]
    Edge --> GW["API Gateway<br/>FastAPI + RBAC + DLP"]

    GW -->|"Layer 2: /classify"| ML["ML Classifier<br/>XLM-RoBERTa (Offline)"]
    GW -->|"Redacted Audit & Users"| DB[("PostgreSQL 15")]
    GW -->|"Clean Prompts"| LLM["Upstream LLM API<br/>(OpenAI-compatible)"]

    Prom["Prometheus"] -->|"Scrape /metrics"| GW
    Prom -->|"Scrape /metrics"| ML
    Prom -->|"Scrape DB"| DB
    Grafana["Grafana<br/>Dashboards & Alerts"] --> Prom
```

For component internals, API contracts, and architectural decisions, see [docs/architecture.md](docs/architecture.md).

---

## Interface Preview

|   Secure Chat (Blocked Prompt / DLP)    |             CISO Analytics Dashboard              |
| :-------------------------------------: | :-----------------------------------------------: |
| ![Secure Chat](docs/assets/chat-ui.png) | ![CISO Dashboard](docs/assets/ciso-dashboard.png) |

|             Grafana Observability Dashboard             |
| :-----------------------------------------------------: |
| ![Grafana Dashboard](docs/assets/grafana-dashboard.png) |

---

## Quick Start (Docker Compose)

Run the full stack locally (Chat UI, CISO Panel, API Gateway, offline ML Classifier, PostgreSQL, Prometheus, and Grafana):

```bash
cp .env.example .env
# Set PROXY_SECRET_KEY (min 32 chars), GRAFANA_ADMIN_PASSWORD, and your LLM API credentials in .env
docker compose up --build
```

Once healthy, create an operator/CISO account and open the apps:

```bash
docker compose exec api python -m app.cli create-user admin@example.com --role ciso
```

| Service        | Local URL                     |
| -------------- | ----------------------------- |
| Secure Chat    | `http://localhost:8080/`      |
| CISO Dashboard | `http://localhost:8080/ciso/` |
| Grafana        | `http://localhost:3000/`      |
| Prometheus     | `http://localhost:9090/`      |

For full local setup, Windows caveats, pre-commit hooks, and Alembic troubleshooting, see **[docs/local-development.md](docs/local-development.md)**.
For production-oriented **Kubernetes (K3s)** deployment with Kustomize and Sealed Secrets, see **[docs/kubernetes-deployment.md](docs/kubernetes-deployment.md)**.

---

## Documentation

| Document                                                       | Description                                                                                        |
| -------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| [docs/architecture.md](docs/architecture.md)                   | System architecture, `/api/chat` request flow, API endpoints, and design decisions                 |
| [docs/local-development.md](docs/local-development.md)         | Local Docker Compose setup, `.env` configuration, user management, pre-commit, and troubleshooting |
| [docs/kubernetes-deployment.md](docs/kubernetes-deployment.md) | Single-node K3s deployment runbook (Kustomize, Sealed Secrets, Day-2 ops, disaster recovery)       |
| [docs/security.md](docs/security.md)                           | Threat model (OWASP LLM Top 10 & MITRE ATLAS), DevSecOps controls, and known limitations           |
| [ml-classifier/README.md](ml-classifier/README.md)             | XLM-RoBERTa model card, SHA-256 verification, sliding windows, latency, and evaluation             |
| [docs/poc/raport-poc.md](docs/poc/raport-poc.md)               | Proof-of-Concept evaluation and threshold calibration report _(Polish)_                            |
| [.github/CONTRIBUTING.md](.github/CONTRIBUTING.md)             | GitFlow workflow, commit conventions, and pull request requirements                                |

---

## Tech Stack

| Layer                 | Technologies                                                                                  |
| --------------------- | --------------------------------------------------------------------------------------------- |
| **Frontends**         | Vue 3, TypeScript, Quasar, Pinia, Chart.js, DOMPurify, Vitest, `nginx-unprivileged`           |
| **API Gateway**       | Python 3.11, FastAPI, Async SQLAlchemy (`asyncpg`), Alembic, JWT (HS256), Argon2              |
| **ML Classifier**     | Python 3.14, FastAPI, PyTorch (CPU), HuggingFace `safetensors` (`xlm-roberta-base`)           |
| **Data & Edge**       | PostgreSQL 15, Nginx (dev), Traefik v3 Ingress (K3s)                                          |
| **Observability**     | Prometheus, `postgres-exporter`, Grafana (provisioned dashboard & 4 alert rules)              |
| **DevSecOps & CI/CD** | GitHub Actions, GHCR, Trivy, Bandit, `detect-secrets`, K3s, Kustomize, Bitnami Sealed Secrets |

---

## Project Context & Team

PromptGuard AI was developed as a 4-person **Engineering Thesis** project, structured around clear domain ownership:

- **DevOps / DevSecOps & Architecture** — container hardening, CI/CD & GHCR pipelines, K3s cluster, Kustomize manifests, Sealed Secrets, NetworkPolicies, and Prometheus/Grafana observability.
- **AI / Machine Learning** — dataset curation, XLM-RoBERTa fine-tuning, offline model verification (`safetensors` + SHA-256), sliding-window inference, and latency benchmarking.
- **Cybersecurity (Red Team)** — attack taxonomy (OWASP LLM Top 10 / MITRE ATLAS), bilingual PL/EN adversarial test suites, PoC evaluation, and end-to-end security testing.
- **Fullstack Engineering** — Secure Chat & CISO Vue 3/Quasar apps, FastAPI gateway, authentication/RBAC, DLP inspection engine, audit API, and Alembic migrations.

---

## License

Copyright © 2026 Maksymilian Polak, Oskar Petrykowski, Łukasz Zieliński, Maks Kupczyk.

This project is licensed under the **[PolyForm Noncommercial License 1.0.0](LICENSE)** — permitted for personal, academic, research, and non-commercial use only; commercial use is prohibited.
