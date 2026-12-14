"""Schema drift: open events for vendor files and tables, resolving them, and table snapshots.

File events come from the drift guard (app.pipeline.guard). Table events come from scheduled checks, which
compare each table's columns and types (read through MCP) with the last accepted snapshot.
"""
from app.core import db
from app.mcp_tools.client import mcp_database
from app.monitoring import alerts
from app.pipeline import guard, runner

ACTIONS = ("map", "accept", "dismiss")


def events(status: str = "open") -> list[dict]:
    if status == "all":
        return db.fetch_all("SELECT * FROM app.drift_events ORDER BY id DESC LIMIT 50")
    return db.fetch_all("SELECT * FROM app.drift_events WHERE status = %s ORDER BY id DESC LIMIT 50", (status,))


def resolve(event_id: int, action: str) -> dict:
    ev = db.fetch_one("SELECT * FROM app.drift_events WHERE id = %s", (event_id,))
    if not ev:
        raise LookupError(event_id)
    if action not in ACTIONS or (action == "map" and ev["kind"] != "file"):
        raise ValueError(f"cannot {action} a {ev['kind']} drift event")
    result: dict = {}
    if action == "map":  # rename the new columns back, then run the job again
        runner.add_aliases(ev["object"], ev["suggestion"])
        result["run"] = runner.run(ev["object"])
    elif action == "accept" and ev["kind"] == "file":
        kept = [c for c in guard.baseline(ev["object"]) if c not in ev["missing"]]
        guard.save_baseline(ev["object"], kept + ev["added"])
    elif action == "accept":
        db.execute("""UPDATE app.schema_baselines SET columns = %s, captured_at = now()
                      WHERE scope = %s AND object = %s""", (db.json(ev["suggestion"]), ev["scope"], ev["object"]))
    status = {"map": "mapped", "accept": "accepted", "dismiss": "dismissed"}[action]
    db.execute("UPDATE app.drift_events SET status = %s, resolved_at = now() WHERE id = %s", (status, event_id))
    return {"id": event_id, "status": status, **result}


async def _snapshot(src: dict) -> dict[str, dict[str, str]]:
    async with mcp_database(src) as mcp:
        tables = await mcp.call("list_tables", schema=src["schema"])
        snap = {}
        for t in tables:
            meta = await mcp.call("describe_table", schema=src["schema"], table=t["table"])
            snap[t["table"]] = {c["name"]: c["type"] for c in meta["columns"]}
    return snap


def _save(scope: str, table: str, cols: dict) -> None:
    db.execute("""INSERT INTO app.schema_baselines (scope, object, columns) VALUES (%s, %s, %s)
                  ON CONFLICT (scope, object) DO NOTHING""", (scope, table, db.json(cols)))


async def check_tables(src: dict) -> int:
    """Compare the source's tables with their baselines; open one event (and alert) per drifted table."""
    scope, snap = f"source:{src['id']}", await _snapshot(src)
    base = {r["object"]: r["columns"] for r in db.fetch_all("SELECT * FROM app.schema_baselines WHERE scope = %s", (scope,))}
    found = 0
    for table, cols in snap.items():
        old = base.get(table)
        if old is None:  # first time we see this table: it becomes the baseline
            _save(scope, table, cols)
            continue
        missing = [c for c in old if c not in cols]
        added = [c for c in cols if c not in old]
        changed = [f"{c}: {old[c]} -> {cols[c]}" for c in cols if c in old and old[c] != cols[c]]
        if not (missing or added or changed) or db.fetch_one(
                "SELECT 1 FROM app.drift_events WHERE scope = %s AND object = %s AND status = 'open'", (scope, table)):
            continue
        db.execute("""INSERT INTO app.drift_events (kind, scope, object, missing, added, changed, suggestion)
                      VALUES ('table', %s, %s, %s, %s, %s, %s)""",
                   (scope, table, db.json(missing), db.json(added), db.json(changed), db.json(cols)))
        alerts.add("warning", f"Table {src['schema']}.{table} changed on {src['name']}",
                   f"removed {missing or 'none'}, added {added or 'none'}, type changes {changed or 'none'}.")
        found += 1
    return found
