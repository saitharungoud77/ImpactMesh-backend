# 11 · Module plan

How the work was split into modules, in build order, so one end-to-end flow worked before the next was added.
New modules are appended here and logged in `10-change-log.md`.

| # | Module | Folder | Done when |
|---|---|---|---|
| 1 | Platform schema, config, DB pool | `backend/app/core`, `backend/sql` | backend starts and creates `app.*` |
| 2 | MCP server + client | `backend/app/mcp_tools` | list/describe/query work; writes are refused (tests) |
| 3 | SQL profiling + Database agent | `backend/app/profiling`, `agents/database_agent.py` | first stable flow: prompt -> DB findings |
| 4 | ETL + data contract | `backend/app/pipeline` | drifted file -> failed run with schema diff |
| 5 | Mock services + request log + chaos | `backend/mock_services` | 84 x 502 after the failed load |
| 6 | API + Pipeline agents | `agents/api_agent.py`, `agents/pipeline_agent.py` | failures, contract and latency findings |
| 7 | RAG + Root cause agent | `backend/app/rag`, `agents/rca_agent.py` | 4-step chain with cited documents |
| 8 | Resolution, approval, executor, validation | `backend/app/resolution`, `services/investigations.py` | ETL green, replays 200, health rises |
| 9 | ~~Alembic migrations~~ (removed; schema changes are SQL fixes) | none | none |
| 10 | Frontend shell + tokens + theme | `frontend/src/components/layout`, `styles` | top nav, dark/light |
| 11 | Pages in journey order | `frontend/src/pages`, `components/features/*` | full demo clickable |
| 12 | Documentation | `README.md`, `context/` | README explains setup; context explains the project |
| 13 | Assistant (chat button on every signed-in page) | `services/assistant.py`, `services/assistant_context.py`, `routes/assistant.py`, `assistant/AssistantPanel.tsx`, `layout/AssistantLauncher.tsx` | answers from README, `context/` and `knowledge/`; read-only |
| 14 | Car-sales pipeline + API | `pipeline/jobs.py`, `pipeline/stock_etl.py`, `core/systems.py`, `mock_services/inventory_api`, `demo/carsales.py` | all three agents and the chain work on carsales |
| 15 | Monitoring: drift guard, scheduled checks, alerts | `pipeline/guard.py`, `monitoring/`, `routes/monitoring.py`, `pages/MonitoringPage.tsx`, `layout/AlertsBell.tsx` | drifted file paused before load; health drop raises an alert |
| 16 | Data Quality page: pipelines made in the app, file check, approved loads, inbox | `pipeline/{filecheck,defs,tablemeta,loader,inbox}.py`, `routes/custom_pipelines.py`, `pages/PipelinesPage.tsx`, `components/features/pipelines/` | bad file shows a quality report; nothing loads until approved; held rows listed |
| 17 | Sign-in, roles, users | `backend/app/auth/`, `routes/auth.py`, `pages/LoginPage.tsx`, `pages/UsersPage.tsx`, `layout/AuthProvider.tsx` | every API call needs a user; viewers cannot approve; approvals show the real name |

## Interfaces fixed up front

- Finding: `{id, agent, source, column, category, issue, severity, affected, sample, meta}`
  (backend `profiling/checks.py`, frontend `lib/types.ts`).
- Fix: `{seq, kind: sql|pipeline|api_replay|advice, title, finding_ids, code, rollback, rationale, impact, params}`.
- Agent event: `{seq, ts, agent, kind: log|status|done|error, text, finding_id?, severity?}`.
