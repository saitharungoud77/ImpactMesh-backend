# Context

Short, factual notes about ImpactMesh AI for people and AI tools that need to understand the project before
changing it. Each file covers one topic. Read them in order the first time; later, open only the one you need.

| File | What it answers |
|---|---|
| [01-project-overview.md](01-project-overview.md) | What ImpactMesh is, the client problem, the demo stories, what is in and out of scope |
| [02-architecture.md](02-architecture.md) | The parts, how they connect, where data lives, safety boundaries, decisions |
| [03-frontend-backend-connection.md](03-frontend-backend-connection.md) | How the React app talks to FastAPI: proxy, client, polling, live events |
| [04-tech-stack.md](04-tech-stack.md) | Every tool, why it is used, and its version |
| [05-end-to-end-flow.md](05-end-to-end-flow.md) | One investigation from question to verified fix, plus the monitoring loop |
| [06-agents.md](06-agents.md) | The five agents: inputs, checks, outputs, and how they are wired |
| [07-api-contract.md](07-api-contract.md) | Every HTTP endpoint with its request and response shape |
| [08-reports.md](08-reports.md) | The report, findings, root-cause chain, fixes, health score and validation |
| [09-skills.md](09-skills.md) | Skills a person needs to run, demo, extend or hand over the project |
| [10-change-log.md](10-change-log.md) | Every change, newest first: added, changed, fixed, removed |
| [11-module-plan.md](11-module-plan.md) | The modules in build order and the interfaces fixed up front |
| [12-demo-script.md](12-demo-script.md) | Click-by-click demos: CRM story, car sales, Prevent, Data Quality |
| [13-known-issues.md](13-known-issues.md) | Gaps and limits, listed before anyone finds them in a demo |

Rules for keeping it useful:

- Facts only, taken from the code. Every code change (feature, fix, deletion) updates the matching file(s)
  **and** adds an entry to `10-change-log.md` in the same change. The full rule is in `CLAUDE.md`.
- Keep each file short (under about 150 lines). Link to code paths instead of copying code.
- The README at the project root stays the place for setup; everything else about the project is here.
