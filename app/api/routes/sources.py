"""/api/sources: databases the agents can investigate, chosen on the Connect page."""
from fastapi import APIRouter, HTTPException

from app.core import sources, systems
from app.schemas.requests import SourceIn
from app.services import data_sources as svc

router = APIRouter(prefix="/api/sources", tags=["sources"])


@router.get("")
def list_sources() -> list[dict]:
    """agents: detection agents with something to check on the source; linked: more than the Database agent."""
    out = []
    for s in sources.list_all():
        agents = systems.agents_for(s)
        out.append({**s, "agents": agents, "linked": len(agents) > 1})
    return out


@router.post("/test")
async def test(body: SourceIn) -> dict:
    return await svc.test(body)


@router.post("")
async def add(body: SourceIn) -> dict:
    result = await svc.add(body)
    if not result["ok"]:
        raise HTTPException(400, result["error"])
    return result


@router.post("/{source_id}/activate")
def activate(source_id: int) -> dict:
    if not sources.get(source_id):
        raise HTTPException(404, "source not found")
    sources.activate(source_id)
    return {"ok": True}


@router.delete("/{source_id}")
def remove(source_id: int) -> dict:
    if source_id == sources.BUILTIN_ID:
        raise HTTPException(400, "the demo database cannot be removed")
    sources.remove(source_id)
    return {"ok": True}


@router.get("/active/tables/{table}")
async def browse(table: str, limit: int = 50) -> dict:
    try:
        return await svc.browse(table, min(max(limit, 1), 200))
    except LookupError:
        raise HTTPException(404, "table not found in the active source") from None
