# Local Development Guide

This guide covers running the complete **PromptGuard AI** stack locally with Docker Compose (or Podman Compose), managing user accounts and database migrations, and configuring local pre-commit quality/security hooks.

---

## 1. Prerequisites

- **Docker** + **Docker Compose v2** (or **Podman** with `podman-docker` and the `docker-compose` plugin)
- **Python 3.11+** (optional, for running `pre-commit` and local unit tests)
- **OpenSSL** (for generating strong local secrets)
- An API key for any OpenAI-compatible LLM provider (e.g., OpenAI, Groq, Gemini OpenAI-compatible endpoint, or local Ollama)

---

## 2. Environment Configuration

Copy the template environment file and generate strong local secrets:

```bash
cp .env.example .env
```

Fill in the required values in `.env`:

| Variable                            | Requirement                     | Notes                                                                                                                   |
| ----------------------------------- | ------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `PROXY_SECRET_KEY`                  | **Required** (min. 32 chars)    | Signs every JWT issued by `api-gateway`; the service refuses to start if shorter. Generate with `openssl rand -hex 32`. |
| `GRAFANA_ADMIN_PASSWORD`            | **Required**                    | Prevents starting Grafana with default `admin/admin` credentials. Generate with `openssl rand -hex 16`.                 |
| `OPENAI_API_KEY`                    | **Required** for live LLM calls | API key for the configured upstream LLM provider.                                                                       |
| `LLM_API_BASE`                      | Optional                        | Defaults to `https://api.openai.com/v1`. Override for Groq, Gemini, or local Ollama.                                    |
| `LLM_MODEL`                         | Optional                        | Defaults to `gpt-4o-mini`.                                                                                              |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Pre-filled for dev              | Mapped automatically to `POSTGRES_*` inside `api-gateway` and `postgres-exporter`.                                      |
| `CLASSIFIER_FAIL_CLOSED`            | Optional (`true` by default)    | When `true`, classifier outages return `503` without calling the LLM. Set `false` only for testing fail-open behavior.  |
| `CLASSIFIER_BLOCK_THRESHOLD`        | Optional (`0.998`)              | Prompt-injection score threshold to block (`403`).                                                                      |
| `CLASSIFIER_REVIEW_THRESHOLD`       | Optional (`0.99`)               | Prompt-injection score threshold to allow and flag for CISO review.                                                     |

> Never commit `.env` to Git. It is ignored by `.gitignore` and scanned by `detect-secrets`.

---

## 3. Running the Stack

Start all services (Nginx reverse proxy, Chat UI, CISO UI, API Gateway, offline ML Classifier, PostgreSQL, Prometheus, `postgres-exporter`, and Grafana):

```bash
docker compose up --build
```

> **First startup note:** The `ml_init` init container downloads and verifies the pinned XLM-RoBERTa weights (~1.1 GB `safetensors`, SHA-256 checked against `ml-classifier/models/xlm-roberta-pi.card.json`) into a named volume, after which the `ml` container runs 100% offline with weights mounted read-only.

### Local Endpoints

| Service            | URL                           | Notes                                                                                   |
| ------------------ | ----------------------------- | --------------------------------------------------------------------------------------- |
| **Secure Chat**    | `http://localhost:8080/`      | Vue 3 + Quasar chat interface                                                           |
| **CISO Dashboard** | `http://localhost:8080/ciso/` | Requires a user with the `ciso` role                                                    |
| **Prometheus**     | `http://localhost:9090/`      | Scrapes `api-gateway`, `ml-classifier`, and `postgres-exporter`                         |
| **Grafana**        | `http://localhost:3000/`      | Login via `GRAFANA_ADMIN_USER` / `GRAFANA_ADMIN_PASSWORD`; open dashboard _PromptGuard_ |

> Grafana provisions its Prometheus datasource, dashboard, and alert rules from `grafana/`. Edit the JSON/YAML files in the repository rather than in the Grafana UI — UI edits are not persisted back to Git.

---

## 4. Creating Users & Granting the CISO Role

In local Compose, the Nginx reverse proxy deliberately does **not** expose `/auth/register`, and there is no HTTP endpoint to promote a user to `ciso`. Both operations are performed by an operator via the gateway CLI:

1. Create a user account (prompts for a password of at least 8 characters; set `PROMPTGUARD_PASSWORD` to script it):

   ```bash
   docker compose exec api python -m app.cli create-user admin@example.com
   ```

2. Grant the `ciso` role (or pass `--role ciso` directly to `create-user` in step 1):

   ```bash
   docker compose exec api python -m app.cli set-role admin@example.com ciso
   ```

3. To revoke CISO privileges, assign `chat_user`:

   ```bash
   docker compose exec api python -m app.cli set-role admin@example.com chat_user
   ```

   Role changes take effect on the user's next request; previously issued tokens do not retain revoked privileges.

---

## 5. Database Migrations (Alembic)

Alembic owns the PostgreSQL schema. In Docker Compose, the `api` container executes `alembic upgrade head` before starting `uvicorn`, and the gateway refuses to serve traffic if the database revision does not match migrations' `head` (fail-closed startup check).

- **Fresh database:** Nothing to do — the first `docker compose up` creates the full schema.
- **Database behind migrations:** If the gateway exits with `database schema is at revision ... but the migrations' head is ...`, run:

  ```bash
  docker compose run --rm api alembic upgrade head
  ```

- **Legacy volume created before Alembic:** If an older `db_data` volume triggers `type "userrole" already exists`, stamp the baseline revision once (touches no tables) and restart:

  ```bash
  docker compose run --rm api alembic stamp 0001
  docker compose up -d api
  ```

  Alternatively, reset the local database completely with `docker compose down -v`.

> Note: In Kubernetes (K3s), migrations are executed by a dedicated one-shot Job ([k8s/11-alembic-job.yaml](../k8s/11-alembic-job.yaml)) rather than inside application replicas.

---

## 6. Code Quality & DevSecOps Hooks (`pre-commit`)

Our CI pipelines enforce linting, formatting, SAST, and secret scanning. Install `pre-commit` hooks locally so issues are caught before pushing:

```bash
pip install pre-commit
pre-commit install
```

### Useful Manual Commands

| Tool               | Scope                                                                    | Command                                                                           |
| ------------------ | ------------------------------------------------------------------------ | --------------------------------------------------------------------------------- |
| **pre-commit**     | Run all hooks across the whole repo                                      | `pre-commit run --all-files`                                                      |
| **Ruff**           | Lint / auto-fix / format Python (`api-gateway/`, `ml-classifier/`)       | `ruff check .`, `ruff check --fix .`, `ruff format .`                             |
| **Prettier**       | Format Vue 3 / TypeScript frontends (`frontend-chat/`, `frontend-ciso/`) | `npx prettier --write .`                                                          |
| **detect-secrets** | Allowlist a verified false positive in unit tests                        | Append `# pragma: allowlist secret` on that line (never use on real credentials!) |

---

## 7. Windows Troubleshooting

- **`docker compose up --build` fails with `additional privileges requested: pass "--allow=fs.read=...\Dockerfile"`:**
  Docker Buildx Bake compares paths case-sensitively. Terminals opened with a lowercase drive letter (`c:\...`, common in VS Code) mismatch the uppercase Dockerfile path. Switch to an uppercase drive letter and re-run:

  ```powershell
  cd C:\path\to\promptguard-ai
  docker compose up --build
  ```

- **Frontend edits do not hot-reload:**
  Docker Desktop on Windows does not forward host filesystem events into bind mounts. Set `VITE_WATCH_POLLING=true` in `.env` and recreate the frontend containers:

  ```bash
  docker compose up -d chat ciso
  ```
