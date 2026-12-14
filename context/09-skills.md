# 09 · Skills needed

What a person needs to know to work on ImpactMesh, by role. "Must" is needed from day one.

## To run and demo it

| Skill | Level | Used for |
|---|---|---|
| Windows terminal (PowerShell), VS Code | Must | Starting backend, mock APIs and frontend; reading errors |
| PostgreSQL basics with pgAdmin | Must | Creating databases, running setup SQL, looking at tables |
| The demo story and the car-sales story | Must | Explaining cause -> effect across database, pipeline and API |
| Ollama or an OpenAI key | Nice | Model-written root-cause narratives and the assistant |

## To change the backend

| Skill | Level | Where |
|---|---|---|
| Python 3.12, type hints, async/await | Must | everything in `backend/app` |
| FastAPI and Pydantic | Must | `api/routes`, `schemas` |
| SQL (PostgreSQL): joins, window functions, information_schema, transactions, DDL | Must | `profiling/checks.py`, fix builders, ETL |
| psycopg 3 (pool, transactions, Jsonb) | Must | `core/db.py`, ETL jobs |
| LangGraph (StateGraph, parallel branches, reducers) | Must for agents | `agents/graph.py`, `agents/state.py` |
| MCP (server tools, stdio client) | Must for DB access | `mcp_tools/` |
| RAG: embeddings, ChromaDB | Nice | `rag/` |
| LLM prompting with grounding and fallbacks | Nice | `rca_agent.py`, `services/assistant.py` |
| OpenAPI / JSON Schema | Nice | API Health contract checks |
| ETL concepts: data contracts, schema drift, idempotent upserts | Must for pipelines | `pipeline/` |
| pytest, ruff | Must | `backend/tests` |

## To change the frontend

| Skill | Level | Where |
|---|---|---|
| React 19 with hooks, TypeScript | Must | `frontend/src` |
| Tailwind CSS 4 and CSS variables (themes) | Must | `styles/`, components |
| React Router (lazy routes) | Must | `App.tsx` |
| Fetch, Server-Sent Events, polling | Must | `lib/api.ts`, `hooks/` |
| Accessibility basics (labels, roles, contrast, reduced motion) | Must | every component |
| framer-motion, CSS keyframes, SVG | Nice | animations, sparkline, Discover page |
| Vite and oxlint | Nice | build, proxy, lint |

## To make it production-ready (next steps)

Security (read-only DB roles, secret encryption, PII masking, auth and roles), observability, deployment
(containers or a cloud VM, managed PostgreSQL), and CI for tests and lint. See `13-known-issues.md`.

## AI-assisted development used here

Claude (with the project's AI-DLC setup for TraceFlow AI) for planning and code; files are kept small
(about 150 lines) and every change is backed up and checked with build, lint and tests.
