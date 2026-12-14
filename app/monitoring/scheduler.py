"""Scheduled checks: run an investigation on a data source every N minutes, keep its health history,
check its tables for drift, and raise alerts when health drops or new failures appear.

A background task started with the app (app.main) looks for due schedules every TICK_S seconds.
"""
import asyncio
import logging

from app.core import db, sources
from app.monitoring import alerts, drift
from app.pipeline import inbox
from app.repositories import investigations as repo
from app.services import investigations as svc

log = logging.getLogger(__name__)
TICK_S = 30
_running: set[int] = set()


async def loop() -> None:
    while True:
        try:
            await tick()
        except Exception:  # one bad tick must not stop monitoring
            log.exception("scheduler tick failed")
        await asyncio.sleep(TICK_S)


async def tick() -> None:
    try:
        await asyncio.to_thread(inbox.scan)  # new files in pipeline inbox folders get checked
    except Exception as exc:  # noqa: BLE001 - inbox problems must not stop scheduled checks
        log.warning("inbox scan failed: %s", exc)
    due = db.fetch_all("""SELECT * FROM app.schedules WHERE enabled AND (last_run_at IS NULL
                          OR last_run_at + make_interval(mins => every_minutes) <= now()) ORDER BY id""")
    for schedule in due:
        await run_schedule(schedule)


async def run_schedule(schedule: dict) -> str | None:
    src = sources.get(schedule["source_id"])
    if not src or schedule["id"] in _running:
        return None
    _running.add(schedule["id"])
    try:
        db.execute("UPDATE app.schedules SET last_run_at = now() WHERE id = %s", (schedule["id"],))
        prompt = f"Scheduled check of {src['name']}"
        inv_id = repo.create(prompt, schedule["agents"])
        await svc.run(inv_id, prompt, schedule["agents"], source_id=src["id"])
        _record(schedule, src, inv_id)
        try:
            await drift.check_tables(src)
        except Exception as exc:  # noqa: BLE001 - drift check is best effort
            log.warning("table drift check failed on %s: %s", src["name"], exc)
        return inv_id
    finally:
        _running.discard(schedule["id"])


def _record(schedule: dict, src: dict, inv_id: str) -> None:
    inv = repo.get(inv_id)
    if not inv or inv["status"] != "completed":
        errors = [e["text"] for e in (inv or {}).get("events") or [] if e.get("kind") == "error"]
        alerts.add("warning", f"Scheduled check failed on {src['name']}",
                   (errors[-1] if errors else "The investigation did not complete.")[:300], inv_id)
        return
    s = inv["report"]["summary"]
    prev = db.fetch_one("SELECT * FROM app.health_history WHERE schedule_id = %s ORDER BY id DESC LIMIT 1",
                        (schedule["id"],))
    db.execute("""INSERT INTO app.health_history (schedule_id, source_id, investigation_id, health, issues,
                  api_failures, failed_runs) VALUES (%s, %s, %s, %s, %s, %s, %s)""",
               (schedule["id"], src["id"], inv_id, s["health_score"], s["issues"], s["api_failures"], s["failed_runs"]))
    if prev and prev["health"] - s["health_score"] >= schedule["drop_threshold"]:
        alerts.add("critical", f"{src['name']} health fell {prev['health']} → {s['health_score']}",
                   f"The scheduled check found {s['issues']} issues. Open the report for the root cause.", inv_id)
    elif prev and (s["api_failures"] > prev["api_failures"] or s["failed_runs"] > prev["failed_runs"]):
        alerts.add("warning", f"New failures on {src['name']}",
                   f"API failures {prev['api_failures']} → {s['api_failures']}, "
                   f"failed pipeline runs {prev['failed_runs']} → {s['failed_runs']}.", inv_id)


def list_schedules() -> list[dict]:
    rows = db.fetch_all("SELECT * FROM app.schedules ORDER BY id")
    for r in rows:
        src = sources.get(r["source_id"])
        r["source_name"] = src["name"] if src else f"source {r['source_id']} (removed)"
        r["history"] = db.fetch_all("""SELECT investigation_id, health, issues, created_at FROM app.health_history
                                       WHERE schedule_id = %s ORDER BY id DESC LIMIT 20""", (r["id"],))[::-1]
    return rows
