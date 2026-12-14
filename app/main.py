"""FastAPI entry point:  uvicorn app.main:app --port 8000"""
import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    assistant,
    auth,
    connections,
    custom_pipelines,
    investigations,
    monitoring,
    operations,
    sources,
)
from app.auth import service as accounts
from app.auth.guard import authorize
from app.core import db
from app.core.config import BACKEND_DIR, get_settings
from app.monitoring import scheduler
from app.rag import store
from app.services import registry

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("impactmesh")


@asynccontextmanager
async def lifespan(_: FastAPI):
    with db.tx() as conn:
        conn.execute((BACKEND_DIR / "sql" / "app_schema.sql").read_text())
    registry.seed_defaults()
    accounts.ensure_admin()
    log.info("knowledge base: %s chunks indexed", store.ingest_folder())
    monitor = asyncio.create_task(scheduler.loop())  # scheduled checks (Monitoring page)
    yield
    monitor.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await monitor
    db.close_pool()


app = FastAPI(title="ImpactMesh AI", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins.split(","),
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)  # sign in is open; /me and /logout check the token themselves
app.include_router(auth.users)
for module in (investigations, connections, operations, sources, assistant, monitoring, custom_pipelines):
    app.include_router(module.router, dependencies=[Depends(authorize)])  # every other /api call needs a user


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}
