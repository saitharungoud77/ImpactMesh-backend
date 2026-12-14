"""/api/investigations: start, stream, read, approve fixes, validate."""
import asyncio
import json

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.auth.guard import actor
from app.core import events
from app.repositories import investigations as repo
from app.schemas.requests import Approval, InvestigationCreate
from app.services import investigations as svc

router = APIRouter(prefix="/api/investigations", tags=["investigations"])


def _get(inv_id: str) -> dict:
    inv = repo.get(inv_id)
    if not inv:
        raise HTTPException(404, "investigation not found")
    return inv


@router.post("", status_code=202)
def start(body: InvestigationCreate, tasks: BackgroundTasks) -> dict:
    inv_id = repo.create(body.prompt, list(body.scope))
    events.publish(inv_id, "orchestrator", "log", "Prompt received. Planning the investigation.")
    tasks.add_task(svc.run, inv_id, body.prompt, list(body.scope))
    return {"id": inv_id}


@router.get("")
def list_investigations() -> list[dict]:
    return repo.list_all()


@router.get("/{inv_id}")
def read(inv_id: str) -> dict:
    inv = _get(inv_id)
    events = inv.pop("events", None) or []
    error = next((e["text"] for e in reversed(events) if e.get("kind") == "error"), None)
    return {**inv, "error": error, "fixes": repo.fixes(inv_id)}


@router.get("/{inv_id}/events")
async def stream(inv_id: str) -> StreamingResponse:
    """Server-sent events: replays past events, then follows until the run ends."""
    stored = _get(inv_id).get("events")

    async def gen():
        if stored:  # finished earlier (or before a restart)
            for e in stored:
                yield f"data: {json.dumps(e)}\n\n"
            return
        seq = 0
        while True:
            for e in events.since(inv_id, seq):
                seq += 1
                yield f"data: {json.dumps(e)}\n\n"
                if e["kind"] in ("done", "error"):
                    return
            await asyncio.sleep(0.3)

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/{inv_id}/fixes/{fix_id}/approve")
def approve(inv_id: str, fix_id: str, body: Approval, request: Request) -> dict:
    if not body.confirm:
        raise HTTPException(400, "approval requires confirm=true")
    try:
        return svc.approve_and_execute(inv_id, fix_id, actor(request))
    except LookupError:
        raise HTTPException(404, "fix not found") from None
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None


@router.post("/{inv_id}/fixes/{fix_id}/done")
def done_by_hand(inv_id: str, fix_id: str, request: Request) -> dict:
    """Suggestion-only SQL that the reviewer ran on the source themselves."""
    try:
        return svc.mark_run_by_hand(inv_id, fix_id, actor(request))
    except LookupError:
        raise HTTPException(404, "fix not found") from None
    except PermissionError as exc:
        raise HTTPException(400, str(exc)) from None


@router.post("/{inv_id}/fixes/{fix_id}/reject")
def reject(inv_id: str, fix_id: str) -> dict:
    svc.reject(fix_id)
    return repo.fix(fix_id)


@router.post("/{inv_id}/validate")
async def validate(inv_id: str) -> dict:
    _get(inv_id)
    return await svc.validate(inv_id)


@router.post("/{inv_id}/knowledge")
def save_to_knowledge(inv_id: str) -> dict:
    _get(inv_id)
    return {"chunks": svc.save_to_knowledge(inv_id)}
