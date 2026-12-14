# ImpactMesh AI · Backend

Repo `ImpactMesh-backend`; the React app is in the `ImpactMesh-frontend` repo. Project overview: `OVERVIEW.md`
(written when both parts were one repo, so its paths start with `backend/` or `frontend/`); notes: `context/`.

FastAPI service with the five agents (LangGraph), the read-only PostgreSQL MCP server, the Data Quality
pipelines, sign-in, monitoring, and three mock APIs used by the demos.

## Needs

- Python 3.11+ (3.12 recommended)
- PostgreSQL 16+ with the `impactmesh` login and database
- Optional: [Ollama](https://ollama.com) with `qwen2.5:7b`, or an OpenAI key

Create the login and database once:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -h localhost -c "CREATE ROLE impactmesh LOGIN PASSWORD 'impactmesh'" -c "CREATE DATABASE impactmesh OWNER impactmesh"
```

## Set up (first time, from this repo's folder)

```powershell
Copy-Item .env.example .env        # then edit .env: ADMIN_USERNAME, ADMIN_PASSWORD, DATABASE_URL, keys
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
```

## Settings (`.env`)

| Setting | What it is |
|---|---|
| `DATABASE_URL` | The `impactmesh` database (platform tables `app.*` and the demo data) |
| `MCP_ALLOWED_SCHEMAS`, `PROFILE_SCHEMA` | Schemas the agents may read (`crm,staging`) and the one they profile (`crm`) |
| `LLM_PROVIDER`, `OLLAMA_URL`, `OLLAMA_MODEL` | Local model for root-cause text and the assistant |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Optional cloud model (keep the key private) |
| `EMBEDDING_BACKEND`, `CHROMA_DIR` | Knowledge search; `onnx` avoids downloading torch |
| `PAYMENTS_API_URL`, `CUSTOMERS_API_URL`, `INVENTORY_API_URL` | The mock APIs |
| `CORS_ORIGINS` | The frontend address |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `SESSION_HOURS` | First admin (created on start if missing) and sign-in length |

`.env` is never committed; `.env.example` is the template.

## Run (from this repo's folder)

Set `$env:PYTHONUTF8="1"` and do not add `--reload` (on Windows it cannot start the MCP subprocess).

```powershell
# terminal 1: the API on http://127.0.0.1:8000 (docs at /docs)
$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# terminal 2: the mock APIs (the first two in the background, the last in front)
Start-Process -NoNewWindow .\.venv\Scripts\python.exe "-m uvicorn mock_services.payments_api.main:app --host 127.0.0.1 --port 8101"
Start-Process -NoNewWindow .\.venv\Scripts\python.exe "-m uvicorn mock_services.customers_api.main:app --host 127.0.0.1 --port 8102"
.\.venv\Scripts\python.exe -m uvicorn mock_services.inventory_api.main:app --host 127.0.0.1 --port 8103
```

The backend creates its tables on start. "Port already in use" means that service is already running.

## Checks

```powershell
ruff check .
.\.venv\Scripts\python.exe -m pytest
```

## Admin account

Created from `ADMIN_USERNAME` / `ADMIN_PASSWORD` on start when that account does not exist. To create one or
reset a password by hand (backend stopped):

```powershell
.\.venv\Scripts\python.exe -m app.auth.create_admin            # typed hidden
.\.venv\Scripts\python.exe -m app.auth.create_admin --visible  # if the terminal will not take hidden typing
```

## Car-sales database (optional demo)

Create a `carsales` database, run `sql/carsales/car_sales.sql` and then `sql/carsales/stock_pipeline_setup.sql`
in pgAdmin, and add it on **Connect → Data sources**. See `sql/carsales/README.md`.

## Layout

```
ImpactMesh-backend/
├── app/
│   ├── main.py            entry point
│   ├── api/routes/        HTTP layer only
│   ├── agents/            LangGraph graph + the five agents
│   ├── auth/              sign-in: passwords, sessions, roles, create_admin
│   ├── mcp_tools/         PostgreSQL MCP server (read-only) and client
│   ├── profiling/         deterministic SQL checks
│   ├── pipeline/          built-in ETL jobs, drift guard, Data Quality pipelines (file check, approved loads)
│   ├── rag/               ChromaDB store
│   ├── resolution/        fix templates and the executor
│   ├── monitoring/        scheduled checks and alerts
│   ├── services/          use cases (run, approve, validate), assistant, API registry
│   ├── repositories/      SQL for platform tables
│   ├── demo/              demo scenario resets
│   ├── schemas/           request bodies
│   └── core/              config, db pool, sources, systems, events, llm client
├── mock_services/         payments-api, customers-api, inventory-api
├── knowledge/             documents indexed for root-cause answers
├── data/vendor/           vendor files the built-in pipelines load
├── sql/                   platform schema, demo seed, carsales scripts
└── tests/
```

More detail: `../context/` (architecture, agents, API contract, known issues).

## On AWS

Terraform in `terraform/`: EC2 for the API and mock APIs, RDS PostgreSQL, an S3 bucket for the
knowledge documents, secrets in SSM. See `terraform/README.md`.
