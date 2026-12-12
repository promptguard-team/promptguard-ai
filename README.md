# PromptGuard AI 🛡️

Secure AI TRiSM-inspired proxy platform featuring an LLM gateway, CISO analytics, and a safe chat interface. Engineering project.

## Architecture

The project is based on a microservices architecture (Monorepo) targeted for deployment on a **k3s** cluster.

- **Frontend Chat:** Vue 3 + Quasar (User interface for prompts)
- **Frontend CISO:** Vue 3 + Quasar (Analytics dashboard for security)
- **API Gateway Proxy:** FastAPI (Authorization gateway and LLM proxy)
- **ML Classifier:** FastAPI + PyTorch (XLM-RoBERTa prompt-injection scoring, Polish and English)
- **Database:** PostgreSQL

## Repository Structure

```text
promptguard-ai/
├── .github/                # CI/CD configuration and Issue templates
├── docs/                   # Project documentation
├── frontend-chat/          # Chat application code
├── frontend-ciso/          # CISO dashboard code
├── api-gateway/            # Proxy gateway code
├── ml-classifier/          # ML model code
├── k8s/                    # Kubernetes deployment manifests
└── docker-compose.yml      # Local development environment
```

## How to Run Locally

You do not need a local k8s cluster for development. We use Docker.

1. Copy the environment variables file:
   `cp .env.example .env` (and fill in the keys)
   - `PROXY_SECRET_KEY` is required and must be at least 32 characters — it
     signs every JWT the gateway issues. Generate one with:
     `openssl rand -hex 32`
   - `GRAFANA_ADMIN_PASSWORD` is required — Grafana will not start with the
     default `admin`/`admin` password. Generate one with:
     `openssl rand -hex 16`
2. Run the entire environment with:
   `docker compose up --build`
3. Open the applications:

   | What       | URL                                                                                                                         |
   | ---------- | --------------------------------------------------------------------------------------------------------------------------- |
   | Chat       | http://localhost:8080/                                                                                                      |
   | CISO panel | http://localhost:8080/ciso/ (needs the `ciso` role, see `docs/LOCAL_SETUP_PL.md`)                                           |
   | Prometheus | http://localhost:9090                                                                                                       |
   | Grafana    | http://localhost:3000 (credentials from `GRAFANA_ADMIN_USER` / `GRAFANA_ADMIN_PASSWORD` in `.env`; dashboard _PromptGuard_) |

   Grafana comes up with the Prometheus datasource and the _PromptGuard_
   dashboard provisioned from `grafana/`. Edit the JSON there, not in the UI:
   changes made in Grafana are not saved back.

### Running on Windows

- **`docker compose up --build` fails with `additional privileges requested:
pass "--allow=fs.read=...\Dockerfile"`.** Compose builds through buildx
  bake, which compares paths case-sensitively. A terminal opened as `c:\...`
  (VS Code does this) gives the build context a lowercase drive letter while
  the Dockerfile path gets an uppercase one, so bake treats the Dockerfile as
  outside the context. Change into the repository with an uppercase drive
  letter and run compose again:

  ```powershell
  cd C:\path\to\promptguard-ai
  docker compose up --build
  ```

- **Frontend edits do not reload.** Docker Desktop on Windows does not pass
  file-change events into bind mounts, so the Vite dev servers never see an
  edit. Set `VITE_WATCH_POLLING=true` in `.env` and recreate the `chat` and
  `ciso` containers (`docker compose up -d chat ciso`). Polling costs some CPU,
  so it is off by default.

### Database schema (Alembic)

Alembic owns the schema. The `api` container runs `alembic upgrade head` before
uvicorn starts (the production image does the same through its entrypoint), and
the gateway refuses to start if the database is not at the migrations' head —
a running gateway with no schema would pass every health check while failing to
audit the prompts it forwards.

- **Fresh database** — nothing to do. The first `docker compose up` creates the
  schema from the migrations.
- **Database created before Alembic was introduced** — the old startup code
  built the tables with `create_all`, and `db_data` survives
  `docker compose down`, so such a volume still exists on most dev machines.
  Its tables are there but unstamped, so the baseline revision fails
  (`type "userrole" already exists`) and the `api` container restarts in a
  loop: compose chains the migration and uvicorn with `&&`.
  Record the baseline as already applied, once, then start normally:

  ```bash
  docker compose run --rm api alembic stamp 0001
  docker compose up -d api
  ```

  `alembic stamp` only writes the revision marker; it changes no tables. Later
  revisions then apply on top of it as usual. To throw the old data away
  instead, run `docker compose down -v` and start again.

**Known limitation — concurrent replicas.** Every gateway container runs
`alembic upgrade head` on startup, and Alembic takes no advisory lock, so on a
first deploy two replicas can run the same migration at once and one of them
loses: it fails, and the startup check then refuses to serve a half-applied
schema, so the container exits non-zero and the orchestrator restarts it. By
then the winner has finished and the restarted replica finds the schema already
at head, so the deploy converges on its own — the failure is loud, fail-closed
and self-healing, not silent. A container restarting once during a schema change
is therefore expected. Removing the restart means taking the upgrade out of the
replicas: a one-shot migration job (a Kubernetes Job, or a dedicated compose
service the others wait on), or wrapping the upgrade in a `pg_advisory_lock`.
Neither is implemented.

## API Gateway Endpoints

- `POST /auth/register` — create an account (email, password). Not exposed
  through the reverse proxy: operators create accounts with
  `docker compose exec api python -m app.cli create-user <email>` instead.
- `POST /auth/login` — exchange credentials for a JWT access token.
- `GET /auth/me` — return the authenticated user's own account.
- `POST /chat` — proxy a prompt to the LLM provider; blocks and audits any
  request or reply containing a detected credential or PESEL. Text is
  inspected in a normalized form (zero-width characters removed, spaced-out
  characters joined, look-alike Cyrillic letters in mixed words mapped to
  Latin) while the original is forwarded; matched secrets are stored in the
  audit as `[REDACTED:<rule>]`. After the rule engine, the prompt is scored by the ML Classifier (Layer 2): at or above
  `CLASSIFIER_BLOCK_THRESHOLD` it is blocked, at or above
  `CLASSIFIER_REVIEW_THRESHOLD` it is allowed but flagged for review. If the
  classifier gives no usable verdict (down, queue full, timeout, malformed
  reply) the request fails closed: `503`, the prompt never reaches the LLM, and
  the audit row records `action = classifier_error`, `ml_status = unavailable`.
  `CLASSIFIER_FAIL_CLOSED=false` switches to fail-open: the prompt is forwarded
  unscored and recorded as `allowed` with `ml_status = unavailable`.
- `GET /health` — liveness check.
- `GET /health/db` — database connectivity check.
- `GET /metrics` — Prometheus exposition: HTTP request counts and latency,
  `/chat` decisions by `action`/`ml_status`, flagged prompts, and classifier
  round-trip time by outcome. Blocked at the nginx edge; scraped directly by
  the compose Prometheus.

## ML Classifier Endpoints

- `POST /classify` — score one prompt; returns `label`, `score` (P(injection))
  and `model_version`. It returns a measurement, never a verdict.
- `GET /health` — readiness probe; reports `model_version` and whether the
  served model is a stub (`false` for the current model).
- `GET /metrics` — Prometheus exposition: HTTP metrics, model inference time,
  the score distribution, and the served `model_version`.

The classifier serves the pinned XLM-RoBERTa model. See
[ml-classifier/README.md](ml-classifier/README.md) for the model, its known
false positives, latency and how to deliver a new version. The gateway
thresholds (block 0.998, review 0.99) were calibrated on the PoC evaluation
set; see [docs/poc/raport-poc.md](docs/poc/raport-poc.md).

## How to Contribute

Please read the [CONTRIBUTING.md](.github/CONTRIBUTING.md) file before writing your first line of code!
