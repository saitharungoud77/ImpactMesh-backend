"""/api/monitoring: scheduled checks, health history, alerts and schema drift events."""
import asyncio

from fastapi import APIRouter, HTTPException

from app.core import db, sources
from app.monitoring import alerts, drift, scheduler
from app.schemas.requests import ScheduleIn, Toggle

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])
_tasks: set[asyncio.Task] = set()  # keep a reference so "run now" tasks are not garbage-collected


@router.get("/schedules")
def list_schedules() -> list[dict]:
    return scheduler.list_schedules()


@router.post("/schedules")
def add_schedule(body: ScheduleIn) -> dict:
    if not sources.get(body.source_id):
        raise HTTPException(404, "data source not found")
    row = db.fetch_one("""INSERT INTO app.schedules (source_id, agents, every_minutes, drop_threshold)
                          VALUES (%s, %s, %s, %s) RETURNING id""",
                       (body.source_id, db.json(body.agents), body.every_minutes, body.drop_threshold))
    return {"id": row["id"]}


@router.patch("/schedules/{schedule_id}")
def toggle_schedule(schedule_id: int, body: Toggle) -> dict:
    db.execute("UPDATE app.schedules SET enabled = %s WHERE id = %s", (body.enabled, schedule_id))
    return {"id": schedule_id, "enabled": body.enabled}


@router.delete("/schedules/{schedule_id}")
def delete_schedule(schedule_id: int) -> dict:
    db.execute("DELETE FROM app.schedules WHERE id = %s", (schedule_id,))
    return {"deleted": schedule_id}


@router.post("/schedules/{schedule_id}/run")
async def run_now(schedule_id: int) -> dict:
    row = db.fetch_one("SELECT * FROM app.schedules WHERE id = %s", (schedule_id,))
    if not row:
        raise HTTPException(404, "schedule not found")
    task = asyncio.create_task(scheduler.run_schedule(row))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return {"started": True}


@router.get("/alerts")
def list_alerts() -> dict:
    return alerts.recent()


@router.post("/alerts/read")
def read_alerts() -> dict:
    alerts.mark_read()
    return {"ok": True}


@router.get("/drift")
def drift_events(status: str = "open") -> list[dict]:
    return drift.events(status)


@router.post("/drift/{event_id}/{action}")
def resolve_drift(event_id: int, action: str) -> dict:
    try:
        return drift.resolve(event_id, action)
    except LookupError as exc:
        raise HTTPException(404, "drift event not found") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
