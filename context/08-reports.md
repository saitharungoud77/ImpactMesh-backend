# 08 · Reports

A finished investigation stores one JSON `report` in `app.investigations.report`, its fixes in `app.fixes`,
and (after re-scan) a `validation`. The Report page shows it answer-first; Fix & Validate works on the fixes.

## Report shape (`services/investigations.py`)

```json
{
  "summary": {"health_score": 40, "issues": 14, "duplicates": 127, "nulls": 84, "data_types": 1,
              "invalid_formats": 9, "orphans": 0, "api_failures": 84, "failed_runs": 1,
              "by_severity": {"High": 4, "Medium": 6, "Low": 0}},
  "findings": [Finding],
  "root_cause": {"chain": [ChainStep], "confidence": 0.95, "narrative": "...", "documents": [...],
                 "linked_findings": ["etl:...", "db:...", "api:..."], "model": {...} | null},
  "stats": {"database": {"tables": 8, "rows": 0, "mcp_calls": 0}, "api": {"requests": 0}, "pipeline": {...}},
  "scope": ["database", "api", "pipeline"],
  "jobs": ["etl_daily_orders"],
  "source": {"id": 0, "name": "Demo database", "schema": "crm", "builtin": true, "dbname": null}
}
```
(The numbers above are illustrative of the demo, not fixed values.)

**Finding**: `{id, agent, source, column, category, issue, severity: High|Medium|Low, affected, sample (<=5 rows),
meta}`. Ids are stable across runs (for example `etl:etl_daily_orders:schema_drift`), which is how validation
matches before and after.

**ChainStep**: `{layer: origin|pipeline|database|api, title, detail, finding_id}`.

**Fix**: `{id, seq, kind: pipeline|api_replay|sql|advice, title, finding_ids, code, rollback, rationale,
impact, params, status: proposed|applied|failed|rejected, approved_by, result}`.
`params.read_only = true` marks a suggestion on an added source.

## Health score (`profiling/checks.health_score`)

`100 - sum(weights)` over **all** findings (database, API and pipeline), with High = 9, Medium = 4, Low = 1,
never below 0. A failed pipeline or failing API lowers the score as much as bad rows do. Validation re-scores
with the same rule over the re-scanned findings.

## Report page sections

| Section | Shows |
|---|---|
| Answer band | Root cause in one sentence, health score, issue count, source |
| Health card | Score out of 100 (and the after-fix score once re-scanned), button to Fix & Validate |
| All issues | Every finding: severity, table/endpoint/job, count, description, link to its fix |

## Validation (`POST /validate`)

Re-runs only the agents in the report's scope on the same source, then per original finding:
`fixed` (gone), `improved` (fewer rows), `flagged for review` (a Flag fix was applied), or `open`.
Result: `{rows, health_before, health_after, open_fixes, open_penalty, pipeline_status}`. `health_after` is the
re-scored findings minus a penalty for every fix still `proposed` or `failed` (the weight of the worst finding it
covers, Medium if none), so it reaches 100 only when every fix is applied, run by hand (`/done`) or rejected.
The Report shows only the score from investigation time; the after-fix score is on Fix & Validate.

## Where reports are used again

- **History** lists them; **Monitoring** draws scheduled ones as a health trend (`app.health_history`).
- **Alerts** link to the report of the check that raised them.
- **Save to knowledge** turns prompt, root cause and applied fixes into an incident document in ChromaDB.
