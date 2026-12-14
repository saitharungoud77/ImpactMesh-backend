# Working rules for this repo (humans and AI coding tools)

Read this file and `context/02-architecture.md` before changing code. Keep both current when the structure changes.

## Context management

- Work on one module at a time. Load only the files of that module plus `lib/types.ts` (frontend) or
  `agents/state.py` (backend) for shared shapes. Do not paste the whole repo into a prompt.
- Each folder has one job (see the structure map in README.md). If a change does not fit a folder's job,
  stop and update `context/02-architecture.md` first.
- Record decisions in `context/02-architecture.md` (Decisions section), not in chat history.
- Known gaps go in `context/13-known-issues.md` the moment you find them.

## Structure rules

- `frontend/` and `backend/` never import from each other. They talk only through `/api`.
- Backend layering: `api/routes` → `services` → (`agents`, `resolution`, `repositories`, `pipeline`, `rag`) → `core`.
  Routes hold no logic. Agents never write to the client database.
- Client data is read only through the MCP server (`mcp_tools/`). Writes happen only in `resolution/executor.py`,
  only for a fix whose approval has been recorded first.
- Detection and SQL are deterministic. The LLM only writes narrative text and must have a template fallback.
- Frontend: pages are thin (compose components, fetch data). Reusable UI goes in `components/shared`,
  page-specific UI in `components/features/<page>`. Colours come from `styles/tokens.css`; never hard-code a
  theme colour in a component.
- Aim for files under ~150 lines with one responsibility. Split before a file grows past that.

## Workflow

1. Plan: write what changes and in which module (a short note in the PR or `context/11-module-plan.md`).
2. Implement in small commits, one module per commit.
3. Check: `cd backend && pytest`, `cd frontend && npm run build && npm run lint`.
4. Run the demo flow in `context/12-demo-script.md` end to end before a demo.
5. Update `context/` in the same change (see below). A change is not done until its context is updated.

## Context folder (keep it current on every change)

`context/` describes the project as it is now. After **any** code change (new feature, bug fix, deletion,
rename, refactor, new or removed dependency, API change):

1. Add an entry at the top of `context/10-change-log.md`: date, type (Added / Changed / Fixed / Removed),
   what changed and why, files touched, and which context files were updated.
2. Update every context file the change affects, for example:
   - new or changed endpoint -> `07-api-contract.md`
   - agent, check or fix logic -> `06-agents.md`
   - report, finding, fix or health-score shape -> `08-reports.md`
   - new page, flow step or monitoring behaviour -> `05-end-to-end-flow.md` (and `01-project-overview.md` for pages)
   - new process, port, table or folder -> `02-architecture.md`
   - frontend/backend wiring (proxy, hooks, polling, SSE) -> `03-frontend-backend-connection.md`
   - package added, removed or upgraded -> `04-tech-stack.md`
3. When something is deleted, remove it from the context files too; never leave a description of code that is gone.
