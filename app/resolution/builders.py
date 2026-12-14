"""Fix templates: one finding category -> one proposed fix. Nothing here executes."""
from app.pipeline.jobs import JOBS

REVIEW_TABLE = """CREATE TABLE IF NOT EXISTS staging.dq_review (
  id serial PRIMARY KEY, table_name text NOT NULL, row_id text NOT NULL, column_name text NOT NULL,
  value text, reason text NOT NULL, flagged_at timestamptz NOT NULL DEFAULT now());"""


IMPACT = {"pipeline": "config change + job re-run", "api_replay": "re-sends logged requests",
          "advice": "not executed", "ddl": "schema change; rollback SQL included"}


def table(f: dict, name: str | None = None) -> str:
    """Schema-qualified table for a finding (the schema the Database agent profiled; crm for the demo)."""
    return f"{f['meta'].get('schema', 'crm')}.{name or f['source']}"


def fix(seq: int, kind: str, title: str, findings: list[dict], code: str, rationale: str, rollback: str | None = None,
        **params) -> dict:
    return {"seq": seq, "kind": kind, "title": title, "finding_ids": [f["id"] for f in findings], "code": code,
            "rollback": rollback, "rationale": rationale, "impact": IMPACT.get("ddl" if params.get("ddl") else kind),
            "params": params}


def dedupe(f: dict) -> dict:
    t, c = table(f), f["column"]
    return fix(30, "sql", f"Soft-merge duplicate {f['source']}", [f], f"""-- keep the oldest record per normalised {c}
WITH ranked AS (
  SELECT id, first_value(id) OVER (PARTITION BY lower(trim({c})) ORDER BY created_at, id) AS keep_id
  FROM {t} WHERE {c} IS NOT NULL AND merged_into IS NULL)
UPDATE {t} t SET merged_into = r.keep_id
FROM ranked r WHERE t.id = r.id AND r.id <> r.keep_id;""",
               "Sets merged_into on newer copies instead of deleting them, as the customer data rules require.",
               rollback=f"UPDATE {t} SET merged_into = NULL WHERE merged_into IS NOT NULL;")


def flag_for_review(f: dict, condition: str, reason: str) -> dict:
    t, c, pk = table(f), f["column"], f["meta"].get("pk") or "id"
    return fix(35, "sql", f"Flag {f['affected']} {f['source']}.{c} values for review", [f], f"""{REVIEW_TABLE}
INSERT INTO staging.dq_review (table_name, row_id, column_name, value, reason)
SELECT '{f['source']}', t.{pk}::text, '{c}', t.{c}::text, '{reason}'
FROM {t} t WHERE {condition};""",
               "These values need a person to decide; the rows are listed for review and left unchanged.",
               rollback=f"DELETE FROM staging.dq_review WHERE table_name = '{f['source']}' AND column_name = '{c}';")


def fill_default(f: dict) -> dict:
    t, c = table(f), f["column"]
    return fix(36, "sql", f"Set missing {f['source']}.{c} to 'Unassigned'", [f],
               f"UPDATE {t} SET {c} = 'Unassigned' WHERE {c} IS NULL;",
               "Makes the gap visible in reports; owners can then assign a real value.",
               rollback=f"UPDATE {t} SET {c} = NULL WHERE {c} = 'Unassigned';")


def price_to_numeric(f: dict) -> dict:
    t, c = table(f), f["column"]
    up = f"ALTER TABLE {t} ALTER COLUMN {c} TYPE numeric(12,2) USING replace(trim({c}), ',', '.')::numeric;"
    down = f"ALTER TABLE {t} ALTER COLUMN {c} TYPE text USING {c}::text;"
    return fix(40, "sql", f"Change {f['source']}.{c} from TEXT to NUMERIC", [f], up,
               "Comma decimals are normalised during the cast, so no row is lost.", rollback=down, ddl=True)


def key_constraints(f: dict, parent: str = "customers") -> dict:
    t, c = table(f), f["column"]
    if not c.endswith("_id"):  # a value column such as a price: NOT NULL only
        return fix(45, "sql", f"Enforce {f['source']}.{c}: NOT NULL", [f], f"ALTER TABLE {t} ALTER COLUMN {c} SET NOT NULL;",
                   "Stops the next bad load at the database. Apply after the pipeline fix, or it fails.",
                   rollback=f"ALTER TABLE {t} ALTER COLUMN {c} DROP NOT NULL;", ddl=True)
    up = (f"ALTER TABLE {t} ALTER COLUMN {c} SET NOT NULL;\n"
          f"ALTER TABLE {t} ADD CONSTRAINT fk_{f['source']}_{c} FOREIGN KEY ({c}) REFERENCES {table(f, parent)}(id) NOT VALID;")
    down = f"ALTER TABLE {t} DROP CONSTRAINT fk_{f['source']}_{c};\nALTER TABLE {t} ALTER COLUMN {c} DROP NOT NULL;"
    return fix(45, "sql", f"Enforce {f['source']}.{c}: NOT NULL and foreign key", [f], up,
               "Stops the next bad load at the database. NOT VALID keeps old orphan rows until they are reviewed. "
               "Apply after the pipeline fix, or NOT NULL fails.", rollback=down, ddl=True)


def pipeline_alias(drift: dict, related: list[dict]) -> dict:
    job = JOBS[drift["meta"].get("job", "etl_daily_orders")]
    aliases = dict(zip(drift["meta"]["unexpected"], drift["meta"]["missing"]))
    lines = "\n".join(f'+  "{k}": "{v}"' for k, v in aliases.items())
    return fix(10, "pipeline", f"Map renamed columns and re-run {job.name}", [drift, *related],
               f"# app.pipeline_config · {job.name}.column_aliases\n {{\n{lines}\n }}\n\n"
               f"# then re-run {job.name} (upsert on {job.key} repairs the partial load)",
               "Follows the ingestion spec: renamed columns are handled with an alias, then the job is re-run.",
               rollback=f"# remove the aliases from {job.name} and re-run", aliases=aliases, job=job.name)


def api_replay(f: dict) -> dict:
    ids = f["meta"]["log_ids"]
    return fix(20, "api_replay", f"Replay {len(ids)} failed {f['source']} calls", [f],
               f"# re-send the logged requests with header X-Replay-Of: <log id>\n"
               f"{f['issue'].split(' → ')[0]}  × {len(ids)}  (log ids {ids[0]}…{ids[-1]})",
               "The endpoint is idempotent per request key, so failed calls can be replayed once the data is fixed.",
               log_ids=ids, service=f["source"])


def advice(f: dict, text: str) -> dict:
    return fix(60, "advice", f"{f['source']}: {f['issue']}", [f], text,
               "Needs a code or config change by the owning team; recorded, not executed.")
