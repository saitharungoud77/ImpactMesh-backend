# 01 · Project overview

## One line

ImpactMesh AI finds the **one root cause** behind failures that appear in several systems at once (database,
APIs, ETL pipelines) and proposes fixes that run **only after a person approves each one**.

Tagline: **Detect. Understand. Resolve. Prevent.**

## The client problem

Data breaks in one place and the damage shows up somewhere else. A supplier renames a column, a nightly job
loads bad rows anyway, and an hour later a different team's API starts failing. Each team sees only its own
symptom, so symptoms get fixed and the cause stays. ImpactMesh looks at all three layers together.

## Demo stories (both built in)

| Story | Source | What breaks | What ImpactMesh links |
|---|---|---|---|
| CRM orders | Demo database (`crm`) | Vendor renames `customer_id` -> `customer_ref` | `etl_daily_orders` failed -> 84 orders with NULL customer -> `payments-api` 502 for those 84 |
| Car sales | `carsales` database (`public`) | Dealer group renames `on_road_price_inr` -> `price_inr` | `etl_vehicle_stock` failed -> vehicles with NULL price -> `inventory-api` 502 on their quotes |

After approved fixes the health score rises (car sales: about 69 -> 100), with before/after counts per check.

## What the user can do (pages)

| Page | Purpose |
|---|---|
| Discover | Home page (dark navy design): 3D hero with the five agent names floating around it, how it works (public, no assistant) |
| Assistant (chat button, bottom right) | On every signed-in page: answers about ImpactMesh and the problems on that page (findings, root cause, which fix solves what, why the score is what it is) |
| Connect | Data sources (any PostgreSQL, read-only), table browser, services, both scenario resets |
| Data Quality (`/pipelines`) | Create a pipeline in the app (source, table, key, columns); check each file (column changes + data quality report) and approve how it loads |
| Command Center | Type a question, pick agents, start an investigation |
| Live Investigation | Watch agents work step by step |
| Report | The problems only: root cause, health score, all issues, and a button to review and fix them |
| Fix & Validate | Each fix as problem -> solution -> human approval -> result; re-scan to measure the new score |
| Monitoring | Scheduled checks, health trend, schema drift guard, drift events |
| History | Past investigations |
| Settings | AI model (Ollama or OpenAI), theme |
| Sign in / Users | Discover is open to everyone; every other page (Start investigation, Connect, ...) asks to sign in first and then opens the page asked for. The gear menu shows who is signed in, Sign out and (admins) Manage users. On Discover the top bar shows only the centred logo (the page's Start investigation opens Connect); inside the app the menu starts at Connect and the logo leads back to Discover |

## Principles

- Detection is plain SQL and code, so numbers are exact and repeatable. The LLM only writes the narrative.
- Agents read client data only through a read-only MCP server.
- Nothing changes data without an explicit human approval; added data sources are read-only for SQL fixes.
- Runs locally: PostgreSQL, Ollama and the app on one Windows machine; no Docker, no cloud required.

## Scope

In: PostgreSQL sources, REST APIs with OpenAPI, CSV-fed ETL jobs, the two scenarios, monitoring and alerts.
Out (POC): login and roles, other database engines, real cloud deployment, PDF export, multi-tenant use.
Known gaps are listed in `13-known-issues.md`.
