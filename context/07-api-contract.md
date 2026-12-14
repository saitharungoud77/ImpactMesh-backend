# 07 · API contract

Base path `/api`, JSON in and out. Errors: `{"detail": "..."}` with 400 (bad input), 403 (read-only fix),
404 (not found), 422 (validation). Interactive docs: `http://127.0.0.1:8000/docs`.

## Investigations (`routes/investigations.py`)

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/investigations` | `{prompt: str 5-4000, scope: ["database"|"api"|"pipeline"]}` | `202 {id}` |
| GET | `/investigations` | | list: `id, prompt, status, created_at, finished_at, saved_to_kb, summary, fixes_applied` |
| GET | `/investigations/{id}` | | investigation + `report` + `fixes` + `validation` + `error` (last error text when it failed; see 08-reports.md) |
| GET | `/investigations/{id}/events` | | Server-Sent Events: `{seq, ts, agent, kind: log|status|done|error, text, finding_id?, severity?}` |
| POST | `/investigations/{id}/fixes/{fix_id}/approve` | `{approved_by: str, confirm: true}` | the fix with `status` and `result` |
| POST | `/investigations/{id}/fixes/{fix_id}/done` | | the fix, `applied` by the signed-in user (suggestion-only SQL run by hand; 400 for other fixes) |
| POST | `/investigations/{id}/fixes/{fix_id}/reject` | | the fix |
| POST | `/investigations/{id}/validate` | | `{rows: [{id, check, before, after, result}], health_before, health_after, pipeline_status}` |
| POST | `/investigations/{id}/knowledge` | | `{chunks}` |

## Connections and sources (`routes/connections.py`, `routes/sources.py`)

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/connections` | | overview: active database (password masked), services, last ETL run, knowledge |
| POST | `/services` | `{name, base_url}` | registered service |
| PUT | `/services/{name}/chaos` | `{latency_ms, require_auth, drop_field}` | chaos settings |
| POST | `/uploads` | multipart CSV/Excel | `{table, rows, columns, schema}`; always into the demo database |
| POST | `/demo/reset` | | `{etl_run, requests, statuses}` |
| GET | `/sources` | | `[{id, name, host, port, dbname, username, schema, active, builtin, linked}]` |
| POST | `/sources/test` | `{name, host, port, dbname, username, password, schema}` | `{ok, tables? , error?}` |
| POST | `/sources` | same | saved and made active |
| POST | `/sources/{id}/activate` | | ok |
| DELETE | `/sources/{id}` | | ok (400 for id 0) |
| GET | `/sources/active/tables/{table}` | | `{columns, rows (<=50), count}` |

## Pipelines, scenarios, knowledge, settings (`routes/operations.py`)

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/pipelines/runs` | | last 20 runs: `id, job, status (running|success|failed|blocked), rows_in, rows_loaded, error, steps, schema_diff` |
| GET | `/pipelines/jobs` | | `[{job, system, file, target, guard, baseline, last_run}]` |
| POST | `/pipelines/{job}/guard` | `{enabled: bool}` | `{job, guard}` |
| POST | `/pipelines/{job}/run` | | the run |
| POST | `/demo/carsales/reset` | | `{first_run, second_run, requests, statuses, note?}` |
| POST | `/demo/carsales/vendor-change` | | `{run, error, guard, requests, statuses}` |
| GET / POST | `/knowledge` | upload .md/.txt | sources / `{chunks}` |
| GET | `/knowledge/search?q=` | | top 5 chunks |
| GET / PUT | `/settings` | `{provider: ollama|openai, model?, openai_api_key?}` | `{provider, model, has_openai_key}` |

## Pipelines made in the app (`routes/custom_pipelines.py`)

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/custom-pipelines` | | pipelines with `source_name, last_upload, inbox` |
| GET | `/custom-pipelines/tables?source_id=` | | `[{table, columns[{name, type, nullable}]}]` |
| POST | `/custom-pipelines` | `{name, source_id, target_table, key_column, columns, required, watch_inbox}` | the pipeline |
| DELETE | `/custom-pipelines/{id}` | | `{deleted}` (its uploads and review rows too) |
| POST | `/custom-pipelines/{id}/check` | multipart file (.csv/.xlsx/.xls) | upload with `report` (columns, mapping, rows, updates, inserts, bad_rows, clean_rows, issues, reasons); nothing written |
| GET | `/custom-pipelines/{id}/uploads` | | upload summaries |
| GET | `/custom-pipelines/uploads/{upload_id}` | | upload + report + `held` rows |
| POST | `/custom-pipelines/uploads/{upload_id}/decide` | `{action: load_all|load_clean|fix_and_load|reject, approved_by, confirm, mapping?}` | upload with `result {loaded, held_back, skipped_duplicates, run_id}` |

`GET /sources` now also returns `agents` (which detection agents have something to check) next to `linked`.

## Sign-in and users (`routes/auth.py`, guard in `auth/guard.py`)

Every other `/api` call needs `Authorization: Bearer <token>` (401 without it, 403 when the role is too low):
viewer = all GETs plus assistant chat and marking alerts read; reviewer = all other writes; admin = sources,
services, settings and users. `/api/health` and `/api/auth/login` are open. Approvals and loads record the
signed-in username (any `approved_by` in the body is ignored).

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/auth/login` | `{username, password}` | `{token, user {id, username, role}}`; 401 on any failure; locked 5 min after 5 failures |
| GET | `/auth/me` | | the signed-in user |
| POST | `/auth/logout` | | `{ok}` (the token stops working) |
| GET / POST | `/users` | `{username, password (8+, mixed), role}` | users without password hashes (admin) |
| PATCH | `/users/{id}` | `{role?, active?, password?}` | the user; switching off or a new password signs them out (admin) |

## Monitoring (`routes/monitoring.py`)

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/monitoring/schedules` | | schedules with `source_name` and `history` (last 20 health points) |
| POST | `/monitoring/schedules` | `{source_id, agents, every_minutes 5-1440, drop_threshold 1-100}` | `{id}` |
| PATCH | `/monitoring/schedules/{id}` | `{enabled}` | `{id, enabled}` |
| DELETE | `/monitoring/schedules/{id}` | | `{deleted}` |
| POST | `/monitoring/schedules/{id}/run` | | `{started: true}` |
| GET | `/monitoring/alerts` | | `{alerts: [{id, created_at, level, title, message, investigation_id, read}], unread}` |
| POST | `/monitoring/alerts/read` | | ok |
| GET | `/monitoring/drift?status=open|all` | | drift events |
| POST | `/monitoring/drift/{id}/map|accept|dismiss` | | `{id, status, run?}` |

## Assistant and health

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/assistant/chat` | `{messages: [{role: user|assistant, content <=2000}] (1-30), page?, investigation_id?}` | `{reply, model, ok}` |
| GET | `/health` | | `{ok: true}` |

## Mock services (not under /api)

`payments-api :8101 POST /v1/payments {order_id}` · `customers-api :8102 GET /customers/{id}` ·
`inventory-api :8103 POST /v1/quotes {vin}`. Each has `/openapi.json` and `/health`, logs every request to
`app.api_request_log`, and honours chaos switches.
