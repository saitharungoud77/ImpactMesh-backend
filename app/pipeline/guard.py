"""Schema drift guard: compares each vendor file with the last good header *before* anything is loaded.

With the guard on, a drifted file pauses the run (status "blocked"), records a drift event and raises an alert,
so bad rows never reach the target table. With it off (the default), the job loads first and checks after,
like the pipelines in the demo incidents.
"""
from app.core import db
from app.monitoring import alerts
from app.pipeline.jobs import JOBS, schema_diff


class Paused(Exception):
    """The guard stopped this run before the load."""


def enabled(job: str) -> bool:
    row = db.fetch_one("SELECT drift_guard FROM app.pipeline_config WHERE job = %s", (job,))
    return bool(row and row["drift_guard"])


def set_enabled(job: str, on: bool) -> None:
    db.execute("""INSERT INTO app.pipeline_config (job, drift_guard) VALUES (%s, %s)
                  ON CONFLICT (job) DO UPDATE SET drift_guard = EXCLUDED.drift_guard, updated_at = now()""", (job, on))


def baseline(job: str) -> list[str]:
    row = db.fetch_one("SELECT columns FROM app.schema_baselines WHERE scope = 'job' AND object = %s", (job,))
    return row["columns"] if row else JOBS[job].expected


def save_baseline(job: str, columns: list[str]) -> None:
    db.execute("""INSERT INTO app.schema_baselines (scope, object, columns) VALUES ('job', %s, %s)
                  ON CONFLICT (scope, object) DO UPDATE SET columns = EXCLUDED.columns, captured_at = now()""",
               (job, db.json(columns)))


def check(job: str, header: list[str], aliases: dict[str, str], run_id: int) -> None:
    """Raise Paused when the guard is on and the file does not match the baseline."""
    diff = schema_diff(baseline(job), header, aliases)
    if not (diff["missing"] or diff["unexpected"]) or not enabled(job):
        return
    suggestion = dict(zip(diff["unexpected"], diff["missing"]))
    db.execute("""INSERT INTO app.drift_events (kind, scope, object, missing, added, suggestion, run_id)
                  VALUES ('file', 'job', %s, %s, %s, %s, %s)""",
               (job, db.json(diff["missing"]), db.json(diff["unexpected"]), db.json(suggestion), run_id))
    msg = f"missing {diff['missing'] or 'none'}, new {diff['unexpected'] or 'none'}"
    alerts.add("warning", f"Drift guard paused {job}", f"Vendor file {JOBS[job].source_file} changed: {msg}. "
               "Nothing was loaded. Map the columns or accept the new schema on the Monitoring page.")
    raise Paused(f"drift guard paused the run before loading: {msg}")
