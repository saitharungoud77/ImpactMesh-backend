"""Custom pipelines created on the Pipelines page (no code): name, data source, target table, columns.

Each one is also exposed as a Job (app.pipeline.jobs) so the Pipeline agent, drift checks and root cause
treat it like the built-in jobs.
"""
from app.core import db, sources
from app.pipeline.jobs import Job

NAME_RE = r"^[a-z][a-z0-9_]{2,40}$"


def list_all() -> list[dict]:
    rows = db.fetch_all("SELECT * FROM app.custom_pipelines ORDER BY id")
    for r in rows:
        src = sources.get(r["source_id"])
        r["source_name"] = src["name"] if src else f"source {r['source_id']} (removed)"
        r["last_upload"] = db.fetch_one("""SELECT id, filename, status, created_at FROM app.pipeline_uploads
                                           WHERE pipeline_id = %s ORDER BY id DESC LIMIT 1""", (r["id"],))
    return rows


def get(pipeline_id: int) -> dict | None:
    return db.fetch_one("SELECT * FROM app.custom_pipelines WHERE id = %s", (pipeline_id,))


def by_name(name: str) -> dict | None:
    return db.fetch_one("SELECT * FROM app.custom_pipelines WHERE name = %s", (name,))


def create(name: str, source_id: int, table: str, key: str, columns: list[str], required: list[str],
           watch_inbox: bool) -> int:
    if key not in columns:
        raise ValueError("the unique key must be one of the expected columns")
    if any(c not in columns for c in required):
        raise ValueError("'must not be empty' columns must be expected columns")
    if by_name(name):
        raise ValueError(f"a pipeline named {name} already exists")
    row = db.fetch_one("""INSERT INTO app.custom_pipelines
                          (name, source_id, target_table, key_column, columns, required, watch_inbox)
                          VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                       (name, source_id, table, key, db.json(columns), db.json(sorted({key, *required})), watch_inbox))
    return row["id"]


def remove(pipeline_id: int) -> None:
    with db.tx() as conn:
        conn.execute("""DELETE FROM app.pipeline_review WHERE upload_id IN
                        (SELECT id FROM app.pipeline_uploads WHERE pipeline_id = %s)""", (pipeline_id,))
        conn.execute("DELETE FROM app.pipeline_uploads WHERE pipeline_id = %s", (pipeline_id,))
        conn.execute("DELETE FROM app.custom_pipelines WHERE id = %s", (pipeline_id,))


def names_for(source_id: int) -> list[str]:
    return [r["name"] for r in db.fetch_all("SELECT name FROM app.custom_pipelines WHERE source_id = %s ORDER BY id",
                                            (source_id,))]


def as_job(name: str) -> Job | None:
    p = by_name(name)
    src = sources.get(p["source_id"]) if p else None
    if not p or not src:
        return None
    system = "demo" if src["builtin"] else (src.get("dbname") or "").lower()
    return Job(p["name"], system, "", f"{src['schema']}.{p['target_table']}", p["key_column"], p["columns"],
               p["required"])
