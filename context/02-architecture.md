# 02 · Architecture

```mermaid
flowchart LR
  UI[React app :5173] -- /api via Vite proxy --> API[FastAPI backend :8000]
  API --> G[LangGraph workflow]
  G --> DB_A[Database agent] -- stdio MCP --> MCP[impactmesh-postgres MCP server, read-only]
  MCP --> PG[(PostgreSQL :5432)]
  G --> API_A[API Health agent] --> LOG[(app.api_request_log)]
  G --> ETL_A[Pipeline agent] --> RUNS[(app.etl_runs)]
  G --> RCA[Root Cause agent] --> RAG[(ChromaDB)]
  RCA --> LLM[Ollama or OpenAI]
  G --> RES[Resolution agent]
  MOCKS[Mock APIs :8101 :8102 :8103] --> LOG
  ETL[ETL jobs] --> PG
  ETL --> RUNS
  SCHED[Scheduler task] --> G
```

Text version: the browser calls the backend through the Vite proxy. The backend runs a LangGraph workflow:
plan, then Database / API Health / Pipeline agents in parallel, then Root Cause, then Resolution. The Database
agent reaches PostgreSQL only through the MCP server. The API and Pipeline agents read logs that the mock APIs
and ETL jobs write. Root Cause searches ChromaDB and asks the LLM for a narrative. A background scheduler runs
the same workflow on a timer.

## Processes

| Process | Port | Code | Started by |
|---|---|---|---|
| Backend (FastAPI + agents + scheduler) | 8000 | `backend/app/main.py` | `uvicorn app.main:app` (no `--reload` on Windows) |
| payments-api (demo) | 8101 | `backend/mock_services/payments_api` | uvicorn |
| customers-api (demo) | 8102 | `backend/mock_services/customers_api` | uvicorn |
| inventory-api (car sales) | 8103 | `backend/mock_services/inventory_api` | uvicorn |
| MCP server | stdio | `backend/app/mcp_tools/server.py` | spawned per use by `mcp_tools/client.py` |
| Frontend | 5173 | `frontend/` | `npm run dev` |
| PostgreSQL | 5432 | `backend/sql/*.sql` | Windows service |
| Ollama (optional) | 11434 | n/a | Ollama app |

## Data stores

| Store | Holds |
|---|---|
| `impactmesh` DB, schema `crm` | Demo client data (customers, orders, payments...) |
| `impactmesh` DB, schema `staging` | Raw vendor rows, review queue (`dq_review`) |
| `impactmesh` DB, schema `app` | ImpactMesh's own records: investigations, fixes, events, etl_runs, api_request_log, services, data_sources, pipeline_config, schema_baselines, drift_events, schedules, health_history, alerts, custom_pipelines, pipeline_uploads, pipeline_review, users, sessions |
| `carsales` DB, schema `public` | Car-sales data + `vehicle_stock` (loaded by `etl_vehicle_stock`) |
| `backend/.chroma` | ChromaDB vectors of `backend/knowledge/*.md` and saved incidents |
| `backend/data/vendor` | Vendor CSV files the ETL jobs read |
| `backend/data/uploads` | Files checked on the Data Quality page (kept until loaded or rejected; not committed) |
| `backend/data/inbox/<pipeline>` | Drop folder for pipelines with "watch inbox"; checked files move to `processed/` |
| `backend/.env` | Backend settings and secrets (never committed; template `backend/.env.example`) |
| `frontend/.env` | Dev-server setting `VITE_PROXY_TARGET` (template `frontend/.env.example`) |

## Systems: which pipeline and API belong to which database

`backend/app/core/systems.py` maps a data source to its jobs and services:
`demo -> etl_daily_orders + payments-api, customers-api`; `carsales -> etl_vehicle_stock + inventory-api`.
A source with no entry is checked by the Database agent only.

## Safety boundaries

- MCP server: approved schema only, one SELECT/WITH, read-only transaction, 10 s timeout, 500 rows.
- The LLM never writes SQL and receives summaries (table, issue, count), not row values.
- Every fix needs `confirm=true` plus a reviewer name; SQL fixes on added sources are refused (403).
- Backend listens on 127.0.0.1 only. No login yet (POC).
- Changes can be undone: every SQL fix (schema changes included) has rollback SQL; deduplication is a soft merge.
- The LLM cannot invent fixes: fix SQL comes from templates in `resolution/builders.py`, never from the model.

## Backend layout (by responsibility)

`api/routes` HTTP · `services` use cases · `agents` LangGraph nodes · `profiling` SQL checks ·
`resolution` fix builders and executor · `pipeline` ETL jobs, drift guard · `monitoring` scheduler, drift,
alerts · `mcp_tools` MCP server/client · `rag` ChromaDB · `core` config, db, sources, systems, llm, events ·
`repositories` persistence · `demo` scenario resets.

## Decisions

- **Data sources chosen in the app.** `core/sources.py` keeps the list (source 0 = demo database from `backend/.env`,
  others in `app.data_sources`). The MCP client starts the server with the chosen source's DSN and one schema,
  so no `.env` edit or restart is needed. SQL fixes on added sources are suggestions only.
- **Systems per source.** `core/systems.py` links a source to its pipelines and APIs, so all three agents and the
  root-cause chain work on any source that has them (demo and carsales today).
- **Deterministic detection, LLM for narrative only.** Reproducible demos, no invented row counts.
- **One PostgreSQL for the POC.** Client data and platform data (`app`) are separate schemas; the MCP server cannot
  read `app`. In production the client database would be a separate connection.
- **Load-then-check ETL, with an optional drift guard.** Mirrors how real pipelines fail and produces the
  cross-system incident; the guard shows how the same failure is prevented.
- **No migrations module.** Schema changes are approved SQL fixes with rollback SQL (Alembic was removed).
- **No Docker, no start scripts.** Native Windows; started by hand in three terminals (see README).
- **Discover page.** The dark 3D design was kept after trying a "Swiss Bright" redesign (backups kept).
- **Pipelines made in the app write only after approval.** A file is checked first (columns + quality report);
  nothing is written until a person picks Load all / Load clean rows / Fix and load and ticks "I reviewed".
  The load uses the source's own login (like `stock_etl`), upserts on the key in one transaction, and puts held
  rows in `app.pipeline_review`. This is the one place an added source is written to.
- **Agents only run where there is something to check.** `systems.agents_for(source)` = database, plus api /
  pipeline when linked; the planner drops the others and says why.
- **Sign-in with three roles.** `auth/guard.authorize` runs on every `/api` router: GET is open to any signed-in
  user, writes need reviewer, sources/settings/users need admin. No extra package: scrypt from the standard
  library and random session tokens (hash stored in `app.sessions`). First admin comes from `backend/.env`.
- **AWS deployment (Terraform, one folder per part).** `backend/terraform`: EC2 (API + mock APIs as systemd
  services, port 8000 only from CloudFront), RDS PostgreSQL (private, encrypted), S3 for knowledge and context
  documents (synced to the instance at boot), secrets in SSM. `frontend/terraform`: private S3 + CloudFront, with
  `/api/*` forwarded to the backend so the app is one HTTPS address. CloudFront to EC2 is HTTP (POC).
- **Frontend on Amplify Hosting.** AWS refused this new account its own CloudFront distributions, so
  `frontend/terraform` uses Amplify Hosting (CloudFront run by Amplify): HTTPS, `/api/<*>` proxied to the backend
  (same origin, no CORS), published by `deploy.ps1` as a zip (no Git connection). Amplify only proxies to HTTPS,
  so nginx on the instance serves the app and `/api` over HTTPS with a Let's Encrypt certificate for `web_domain`
  (default `<ip>.sslip.io`), renewed by a systemd timer (`web.sh`, published by `web-deploy.ps1`).
- **Deploys.** Frontend: `.github/workflows/frontend.yml` on push to `main` (lint, build, `terraform apply` with
  state in S3 so the app is created once and reused, publish to Amplify). Backend: `backend-deploy.ps1` by hand;
  `backend/.github/backend.yml` is kept for reference only (GitHub runs workflows only from `.github/workflows/`).

- **Two repos.** `ImpactMesh-backend` (API, agents, mock APIs, backend Terraform) and `ImpactMesh-frontend`
  (React app, Amplify Terraform), each with its own pipeline. The instance runs the backend repo from
  `/opt/impactmesh/backend`.

Record new decisions here, not in chat history.
