# 06 · Agents

Five agents plus a planner, wired as a LangGraph `StateGraph` in `backend/app/agents/graph.py`:

`START -> plan -> (database | api | pipeline, in parallel) -> rca -> resolution -> END`

Shared state (`agents/state.py`): `inv_id, prompt, scope, findings (appended), stats (merged), root_cause,
fixes, source, source_id`. Agents report progress with `core/events.publish` (shown live in the UI).

| Agent | File | Reads | Produces |
|---|---|---|---|
| Orchestrator (plan) | `graph.py` | prompt, chosen scope, active or scheduled source | final scope + public source info |
| Database Intelligence | `database_agent.py` | the source's schema, through MCP only | findings: duplicate, null, invalid_format, data_type, orphan, schema |
| API Health | `api_agent.py` | `app.api_request_log` (24 h) for the source's services + each service's `/openapi.json` | findings: failure, auth, latency, contract |
| Pipeline Monitoring | `pipeline_agent.py` | `app.etl_runs` for the source's jobs, vendor folder | findings: failed_run, schema_drift, drift_blocked, missing_file, late_data, file_waiting (pipelines made on the Data Quality page) |
| Root Cause | `rca_agent.py` | all findings, ChromaDB, one MCP verification query | `root_cause`: chain, confidence, narrative, documents, linked_findings |
| Resolution | `resolution_agent.py` | findings + linked ids | proposed fixes (nothing executes) |

## Database checks (`profiling/checks.py`)

Per table, after describing all tables first: duplicates (normalised text), NULLs (with `by_batch` when the
table has `batch_id`), invalid emails, numbers stored as text (skips phone, zip, vin, code, account...),
orphan foreign keys (joined on the parent's real primary key), tables without a primary key. A failing check
skips that table with a log line instead of failing the investigation.

## Root-cause chain (how linking works)

1. `schema_drift` finding (missing + new columns, run id, target table, key, system).
2. `failed_run` of the same job.
3. A `null` finding on the target table and missing column whose `by_batch` includes that run id.
4. API `failure` findings whose request keys (`order_id` or `vin`) have that column NULL, checked with
   `SELECT count(*) ... WHERE <col> IS NULL AND <key> IN (...)` through MCP.
Confidence = 0.35 + 0.15 per chain step (+0.1 if an incident document matched), max 0.97.

## Fix kinds (`resolution/builders.py`, `resolution/executor.py`)

| Kind | Example | Runs as |
|---|---|---|
| `pipeline` | Map `price_inr` -> `on_road_price_inr`, re-run `etl_vehicle_stock` | alias in `app.pipeline_config`, job re-run |
| `api_replay` | Replay 60 failed inventory-api calls | re-send logged requests with `X-Replay-Of` |
| `sql` | Soft-merge duplicates, flag for review, NOT NULL, type change | SQL in a transaction; DDL carries rollback SQL |
| `advice` | Token rotation, latency, contract | recorded only |

On added sources, `sql` fixes are suggestions only (`read_only`, approval returns 403); pipeline and API fixes
can run because they act through the client's own pipeline and API.

The planner keeps only agents with something to check on the source (`core/systems.agents_for`): Database always,
API when a service is linked, Pipeline when a built-in job or a Pipelines-page pipeline targets it.

## What each agent needs to run

| Agent | Needs |
|---|---|
| Database | PostgreSQL reachable with the source's credentials; MCP subprocess (no uvicorn `--reload`) |
| API Health | Mock APIs running (8101/8102 demo, 8103 car sales) and traffic logged |
| Pipeline | Vendor files in `backend/data/vendor`; job runs recorded |
| Root Cause | ChromaDB index; LLM optional (template fallback) |
| Resolution | nothing external |
