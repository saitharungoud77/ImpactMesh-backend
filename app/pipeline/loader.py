"""Custom pipelines: check an incoming file, then load it only after a person approves.

check_file(): stores the file, matches its columns, runs the data checks, saves a quality report (status
"waiting"). Nothing is written to the target table.
decide(): the reviewer's choice: load_all, load_clean (bad rows held back), fix_and_load (safe fixes, then
clean rows), or reject. The load is one transaction with the data source's login, recorded in app.etl_runs.
"""
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql

from app.core import db, sources
from app.core.config import BACKEND_DIR
from app.pipeline import defs, filecheck, tablemeta

UPLOADS = BACKEND_DIR / "data" / "uploads"
ACTIONS = ("load_all", "load_clean", "fix_and_load", "reject")


def _prepare(p: dict, path: Path, mapping: dict[str, str]) -> list[dict]:
    """File rows renamed with the mapping, keeping only the pipeline's columns and the original row number."""
    out = []
    for i, r in enumerate(filecheck.read(path), start=1):
        item: dict = {"_row": i}
        for name, value in r.items():
            col = mapping.get(name, name)
            if col in p["columns"]:
                item[col] = value
        out.append(item)
    return out


def _facts(p: dict, rows: list[dict]) -> tuple[dict, set[str], dict]:
    types = {c: m for c, m in tablemeta.columns(p["source_id"], p["target_table"]).items() if c in p["columns"]}
    keys = [r[p["key_column"]] for r in rows if r.get(p["key_column"])]
    existing = tablemeta.existing_values(p["source_id"], p["target_table"], p["key_column"], keys)
    refs = {}
    for col, (parent, pcol) in tablemeta.foreign_keys(p["source_id"], p["target_table"]).items():
        if col in p["columns"]:
            vals = [r[col] for r in rows if r.get(col)]
            refs[col] = (parent, tablemeta.existing_values(p["source_id"], parent, pcol, vals))
    return types, existing, refs


def check_file(pipeline_id: int, filename: str, data: bytes) -> dict:
    p = defs.get(pipeline_id)
    if not p:
        raise LookupError("pipeline not found")
    UPLOADS.mkdir(parents=True, exist_ok=True)
    path = UPLOADS / f"{pipeline_id}_{uuid4().hex[:8]}_{Path(filename).name}"
    path.write_bytes(data)
    header = filecheck.header(path)
    cols = filecheck.match_columns(p["columns"], header)
    mapping = {**cols["auto"], **cols["suggestions"]}
    rows = _prepare(p, path, mapping)
    issues, reasons, updates = filecheck.check(rows, p["key_column"], p["required"], *_facts(p, rows))
    report = {"columns": cols, "mapping": mapping, "rows": len(rows), "updates": updates,
              "inserts": len(rows) - updates, "bad_rows": len(reasons), "clean_rows": len(rows) - len(reasons),
              "issues": issues, "reasons": {str(k): v for k, v in list(reasons.items())[:500]}}
    row = db.fetch_one("""INSERT INTO app.pipeline_uploads (pipeline_id, filename, stored_path, report)
                          VALUES (%s, %s, %s, %s) RETURNING *""", (pipeline_id, filename, str(path), db.json(report)))
    return row


def _upsert(p: dict, rows: list[dict]) -> int:
    src = sources.get(p["source_id"])
    schema, cols, key = src["schema"].split(",")[0].strip(), p["columns"], p["key_column"]
    q = sql.SQL("INSERT INTO {s}.{t} ({cols}) VALUES ({vals}) ON CONFLICT ({k}) DO UPDATE SET {sets}").format(
        s=sql.Identifier(schema), t=sql.Identifier(p["target_table"]),
        cols=sql.SQL(", ").join(map(sql.Identifier, cols)),
        vals=sql.SQL(", ").join(sql.Placeholder() * len(cols)), k=sql.Identifier(key),
        sets=sql.SQL(", ").join(sql.SQL("{c} = EXCLUDED.{c}").format(c=sql.Identifier(c)) for c in cols if c != key))
    with psycopg.connect(src["dsn"]) as conn, conn.cursor() as cur:
        cur.executemany(q, [[r.get(c) or None for c in cols] for r in rows])
    return len(rows)


def decide(upload_id: int, action: str, approved_by: str, mapping: dict[str, str] | None = None) -> dict:
    up = db.fetch_one("SELECT * FROM app.pipeline_uploads WHERE id = %s", (upload_id,))
    if not up:
        raise LookupError("upload not found")
    if up["status"] != "waiting" or action not in ACTIONS:
        raise ValueError(f"cannot {action}: this file is already {up['status']}")
    if action == "reject":
        return _finish(up, "rejected", action, approved_by, {"note": "file rejected; nothing loaded"})
    p = defs.get(up["pipeline_id"])
    rows = _prepare(p, Path(up["stored_path"]), mapping if mapping is not None else up["report"]["mapping"])
    if missing := [c for c in p["columns"] if rows and c not in rows[0]]:
        raise ValueError(f"the file still has no {missing}; map those columns first")
    facts = _facts(p, rows)
    if action == "fix_and_load":
        rows = filecheck.fix(rows, p["key_column"], facts[0])
    _, reasons, _ = filecheck.check(rows, p["key_column"], p["required"], *facts)
    keep = rows if action == "load_all" else [r for r in rows if r["_row"] not in reasons]
    seen, unique = set(), []
    for r in keep:  # an upsert cannot take two copies of one key
        if r.get(p["key_column"]) and r[p["key_column"]] not in seen:
            seen.add(r[p["key_column"]])
            unique.append(r)
    held = [] if action == "load_all" else [r for r in rows if r["_row"] in reasons]
    try:
        loaded = _upsert(p, unique)
    except psycopg.Error as exc:
        raise ValueError(f"the database refused the load (nothing was written): {str(exc).splitlines()[0]}") from exc
    with db.tx() as conn, conn.cursor() as cur:
        cur.executemany("INSERT INTO app.pipeline_review (upload_id, row_no, reasons, row) VALUES (%s, %s, %s, %s)",
                        [(upload_id, r["_row"], db.json(reasons.get(r["_row"], [])), db.json(r)) for r in held])
    result = {"loaded": loaded, "held_back": len(held), "skipped_duplicates": len(keep) - len(unique)}
    run = db.fetch_one("""INSERT INTO app.etl_runs (job, source_file, status, rows_in, rows_loaded, steps, finished_at)
                          VALUES (%s, %s, 'success', %s, %s, %s, now()) RETURNING id""",
                       (p["name"], up["filename"], len(rows), loaded, db.json([
                           {"step": "check", "status": "ok", "detail": f"{up['report']['bad_rows']} rows with issues"},
                           {"step": "approve", "status": "ok", "detail": f"{action} by {approved_by}"},
                           {"step": "load", "status": "ok",
                            "detail": f"{loaded} rows upserted, {len(held)} held back"}])))
    return _finish(up, "loaded", action, approved_by, {**result, "run_id": run["id"]})


def _finish(up: dict, status: str, action: str, by: str, result: dict) -> dict:
    return db.fetch_one("""UPDATE app.pipeline_uploads SET status = %s, decision = %s, approved_by = %s, result = %s,
                           decided_at = now() WHERE id = %s RETURNING *""",
                       (status, action, by, db.json(result), up["id"]))


def held_rows(upload_id: int) -> list[dict]:
    return db.fetch_all("SELECT row_no, reasons, row FROM app.pipeline_review WHERE upload_id = %s ORDER BY row_no",
                        (upload_id,))
