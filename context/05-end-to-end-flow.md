# 05 · End-to-end flow

## A. Investigation (Connect -> Fix)

1. **Connect.** Pick the active data source (Demo database or an added PostgreSQL, e.g. `carsales`).
   Optionally press a scenario reset to create the incident.
2. **Command Center.** Type a question, tick agents. `POST /api/investigations {prompt, scope}` -> `202 {id}`.
   A row is created in `app.investigations` (`INV-<n>`), and the graph starts in the background.
3. **Plan** (`agents/graph.py`). Uses the chosen scope; if the source has no linked pipeline/API, only the
   Database agent runs. Logs the plan.
4. **Detect, in parallel.**
   - Database agent: lists and describes tables through MCP, runs checks per table.
   - API Health agent: reads the last 24 h of `app.api_request_log` for the source's services.
   - Pipeline agent: reads `app.etl_runs` for the source's jobs.
5. **Root cause.** Links pipeline drift -> failed run -> NULL rows in that run's batch -> API failures for the
   same keys (verified with an MCP query). Retrieves 4 documents from ChromaDB. The LLM writes 3-4 sentences;
   without a model, a template does.
6. **Resolution.** One fix per finding (pipeline alias + re-run, API replay, SQL with rollback, or advice).
   SQL without DDL gets a dry-run count. Everything is stored as `proposed`; nothing runs.
7. **Live Investigation** streams the events (SSE) as they happen.
8. **Report** reads the stored report: answer band, health score, all issues, "Review and approve fixes".
9. **Fix & Validate.** The reviewer ticks "I reviewed this change" and approves; the executor runs it and
   stores the result. **Re-scan and validate** re-runs only the agents in scope and compares before/after.
10. Optionally **Save to knowledge**: the incident becomes a ChromaDB document for future root-cause runs.

## B. Monitoring loop (Prevent)

1. **Schedule.** Monitoring -> add a check (source, agents, every N >= 5 minutes, drop threshold).
2. Every 30 s the scheduler finds due schedules and runs the same investigation on that source.
3. The health score and failure counts go to `app.health_history` (the trend line).
4. **Alert** in the bell when health fell by the threshold or API/pipeline failures increased.
5. **Table drift.** The source's tables are described through MCP and compared with the last snapshot;
   removed/added columns or type changes open a drift event and an alert.

## C. Drift guard (per pipeline)

1. Monitoring -> turn the guard on for a job.
2. When the job runs, the vendor file header is compared with the baseline **before** loading.
3. Drift -> run status `blocked`, nothing loaded, drift event + alert.
4. Resolve: **Map and re-run** (alias new -> old column, run again), **Accept new schema**, or **Dismiss**.
5. Every successful run updates the baseline.

## D. Assistant (chat button)

Any signed-in page -> round chat button (bottom right) -> `POST /api/assistant/chat` with the page name and, on
Live Investigation / Report / Fix & Validate, the investigation id. The answer is grounded in README, `context/`,
`backend/knowledge/` and live context from `services/assistant_context.py`: that investigation's problems, root
cause, fixes with status and approver, and re-scan result (else the latest investigation). Read-only: it never
runs anything.

## E. App start

`index.html` shows the splash (about 2.2 s) -> React mounts -> Discover page. Backend start creates/updates the
`app` schema, seeds services, indexes `backend/knowledge` into ChromaDB and starts the scheduler.
