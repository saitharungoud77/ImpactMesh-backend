# ImpactMesh AI

**AI-powered enterprise data and application reliability platform. Detect. Understand. Resolve. Prevent.**

Five agents investigate a PostgreSQL database, REST APIs and an ETL pipeline together, find the root cause
across them, and propose fixes that run only after a person approves each one.

> Proof of concept. The demo scenario uses a sample CRM database and two mock microservices.
> See [context/13-known-issues.md](context/13-known-issues.md) before showing it to anyone.

## What the demo shows

1. A vendor renames `customer_id` to `customer_ref` in the daily orders file.
2. `etl_daily_orders` loads the file anyway and fails its quality check, leaving 84 orders with NULL `customer_id`.
3. `payments-api` returns 502 for those 84 orders.
4. One prompt starts an investigation. The Database agent profiles the schema through an **MCP server**,
   the API agent reads request logs and checks responses against **OpenAPI**, the Pipeline agent reads run logs,
   and the Root Cause agent links all three and cites the knowledge base (**RAG**).
5. The Resolution agent proposes 8 fixes. Each one is approved separately. The pipeline fix adds a column alias
   and re-runs the job (failed → success), the 84 failed calls are replayed (502 → 200), and two SQL schema
   changes (each with rollback SQL) harden the schema.
6. "Re-scan and validate" proves it: the health score rises, with before and after counts per check (it reaches
   100 only when every fix is applied, run by hand or rejected).

The same run also finds 127 duplicate customers, 9 invalid emails, prices stored as text and 7 employees
without a department.

**Car-sales scenario (your own data).** With the `carsales` database added on **Connect**, the same story runs on
it: `etl_vehicle_stock` loads a dealer stock file whose `on_road_price_inr` column was renamed to `price_inr`, the
prices land as NULL, and `inventory-api` (port 8103) returns 502 for those cars' quotes. One-time setup: run
`backend/sql/carsales/stock_pipeline_setup.sql` on carsales in pgAdmin, then **Connect → Reset car-sales scenario**.

**Data Quality (check before load).** Create a pipeline in the app, then check each file before it loads: column
changes and a data quality report (duplicates, empty values, wrong formats, existing rows, unknown references).
Nothing is written until you choose Load all, Load clean rows only, Fix and load, or Reject, and confirm.

**Sign-in and the assistant.** Discover is public; every other page needs sign-in (viewer, reviewer or admin).
A chat button on every signed-in page explains the problems on screen and which fix solves what.

**Monitoring (Prevent).** Scheduled checks investigate a source every N minutes, keep a health trend, compare table
columns with the last snapshot, and raise alerts in the bell (top right). The schema drift guard, per pipeline,
pauses a run *before* loading when the vendor file's columns changed; resolve it with Map and re-run or Accept.

## Quick start (Windows)

Needs Python 3.11+ (3.12 recommended), Node 20+, a local PostgreSQL 16+ and, optionally, [Ollama](https://ollama.com)
with `qwen2.5:7b`. No Docker. Create the `impactmesh` login and database once:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -h localhost -c "CREATE ROLE impactmesh LOGIN PASSWORD 'impactmesh'" -c "CREATE DATABASE impactmesh OWNER impactmesh"
```

First time only, set up the backend and frontend (PowerShell, from the project root). Each part has its own
README, `.env.example` and `.gitignore`: [backend/README.md](backend/README.md), [frontend/README.md](frontend/README.md).
To run it on AWS: [backend/terraform](backend/terraform/README.md) (EC2 + RDS + S3 docs) first, then
[frontend/terraform](frontend/terraform/README.md) (AWS Amplify Hosting: HTTPS, `/api` forwarded to the backend;
AWS has not allowed this account its own CloudFront distributions). Pushes to `main` deploy the frontend
(`.github/workflows/frontend.yml`); the backend is updated with `backend/terraform/backend-deploy.ps1`. The instance also serves the site itself over HTTPS (`web-deploy.ps1`).

```powershell
cd backend; Copy-Item .env.example .env           # then edit backend\.env: ADMIN_PASSWORD, DB passwords, keys
py -3.12 -m venv .venv; .\.venv\Scripts\python -m pip install -r requirements-dev.txt; cd ..
cd frontend; Copy-Item .env.example .env; npm ci; cd ..
```

Then start the parts in three terminals as shown in [Running the parts by hand](#running-the-parts-by-hand). The
backend creates its own tables on start; **Connect → Reset demo scenario** loads the demo data.

- App: http://localhost:5173 · API docs: http://localhost:8000/docs
- **Sign in** with `ADMIN_USERNAME` / `ADMIN_PASSWORD` from `backend/.env` (the backend creates that admin on its first
  start). Add more people on **Users** (gear menu → Manage users): viewer (look only), reviewer (investigate, approve), admin.
- The first backend start downloads the embedding model (about 80 MB). Without a reachable Ollama model,
  root-cause text falls back to a template; everything else works.

Then: **Connect → Reset demo scenario → Command Center → Run investigation → Report → Fix & Validate.**
The full click-through is in [context/12-demo-script.md](context/12-demo-script.md). Other PostgreSQL databases can be added
from **Connect → Data sources** and investigated read-only.

## Running the parts by hand

Three terminals (PowerShell); start the mock APIs in one with `Start-Process -NoNewWindow` for all but the last. Set `$env:PYTHONUTF8="1"` in each backend terminal, and do not add `--reload`
(on Windows the reloader cannot start the MCP server's subprocess).

```powershell
# backend (terminal 1), from backend\ - first time: py -3.12 -m venv .venv; .\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# mock services (terminal 2, from backend\): Start-Process -NoNewWindow for the first two, the last in front
.\.venv\Scripts\python.exe -m uvicorn mock_services.payments_api.main:app --host 127.0.0.1 --port 8101
.\.venv\Scripts\python.exe -m uvicorn mock_services.customers_api.main:app --host 127.0.0.1 --port 8102
.\.venv\Scripts\python.exe -m uvicorn mock_services.inventory_api.main:app --host 127.0.0.1 --port 8103   # car-sales quotes

# frontend (terminal 3), from frontend\ - first time: npm ci
npm run dev    # http://localhost:5173; forwards /api to the backend set in frontend\.env

# tests, from backend\
.\.venv\Scripts\python.exe -m pytest
```

Set `EMBEDDING_BACKEND=onnx` in `backend/.env` to skip torch and sentence-transformers on a laptop.

## Structure map

```
ImpactMesh-AI/
├── frontend/                     React + Vite + TypeScript (own README, package.json, .env.example, .gitignore)
│   └── src/
│       ├── pages/                one thin file per route (12, including Login and Users)
│       ├── components/
│       │   ├── layout/           AppShell, TopNav, SettingsMenu, AlertsBell, AuthProvider, AssistantLauncher
│       │   ├── shared/           GlassCard, StatusPill, CodeBlock, PageHeader, ...
│       │   └── features/<page>/  page-specific pieces: investigation/AgentGraph, fix/FixDetail, ...
│       ├── hooks/                useAsync, useAuth, useInvestigation (SSE), useTheme
│       ├── lib/                  api.ts (typed client + token), auth, pipelines and type files
│       └── styles/               tokens.css (dark + light), components.css, login.css
│   └── terraform/                AWS: Amplify Hosting (HTTPS, /api to the backend)
├── backend/                      FastAPI (own README, requirements, .env.example, .gitignore)
│   ├── app/
│   │   ├── main.py               entry point
│   │   ├── api/routes/           HTTP layer only
│   │   ├── agents/               LangGraph graph + the five agents
│   │   ├── mcp_tools/            PostgreSQL MCP server (read-only) and client
│   │   ├── profiling/            deterministic SQL checks
│   │   ├── rag/                  ChromaDB store
│   │   ├── auth/                 sign-in: passwords, sessions, roles
│   │   ├── pipeline/             built-in ETL jobs, drift guard, Data Quality pipelines
│   │   ├── monitoring/           scheduled checks and alerts
│   │   ├── resolution/           fix templates and the executor
│   │   ├── services/             use cases (run, approve, validate), assistant, API registry
│   │   ├── repositories/         SQL for platform tables
│   │   ├── schemas/              request bodies
│   │   ├── demo/                 demo scenario resets
│   │   └── core/                 config, db pool, sources, systems, events, llm client
│   ├── mock_services/            payments-api, customers-api, inventory-api, shared chaos + request logging
│   ├── knowledge/                docs indexed into RAG
│   ├── data/vendor/              the vendor files the built-in pipelines load
│   ├── sql/                      platform schema, demo seed, carsales scripts
│   ├── terraform/                AWS: EC2 + RDS PostgreSQL + S3 docs + SSM secrets
│   └── tests/
├── .github/workflows/frontend.yml  frontend pipeline: lint, build, Terraform (Amplify), publish
├── context/                      project notes: overview, architecture, agents, API, demo script, known issues
├── .gitignore                    keeps secrets out everywhere; backend/ and frontend/ have their own
└── CLAUDE.md                     rules for AI coding tools working in this repo
```

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | React 19, Vite, TypeScript, Tailwind CSS 4, Framer Motion, React Three Fiber |
| Backend | Python, FastAPI, LangGraph |
| Database access | MCP Python SDK (stdio server, read-only transaction, approved schemas only) |
| RAG | ChromaDB + sentence-transformers (all-MiniLM-L6-v2) |
| LLM | Ollama (default, local) or OpenAI (optional key on the Settings page) |
| Runtime | Local PostgreSQL 16+ (tested on 18), started by hand in three terminals; no Docker |
| Cloud (optional) | Terraform: EC2 + RDS + S3 (backend), AWS Amplify Hosting (frontend) |

## Docs

Everything lives in [context/](context/README.md), one short file per topic:
overview, architecture and decisions, frontend-backend connection, tech stack, end-to-end flow, agents,
API contract, reports, skills, change log, module plan, [demo script](context/12-demo-script.md) and
[known issues](context/13-known-issues.md).
