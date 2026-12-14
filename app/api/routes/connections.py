"""/api/connections, /api/services, /api/uploads, /api/demo: the Connect page."""
import io
import re

import pandas as pd
from fastapi import APIRouter, HTTPException, UploadFile
from sqlalchemy import create_engine

from app.core import db, sources, systems
from app.core.config import get_settings
from app.demo import scenario
from app.mcp_tools.client import mcp_database
from app.rag import store
from app.schemas.requests import Chaos, ServiceRegister
from app.services import registry

router = APIRouter(prefix="/api", tags=["connections"])


@router.get("/connections")
async def overview() -> dict:
    src = sources.active()
    try:
        async with mcp_database(src) as mcp:
            tables = await mcp.call("list_tables", schema=src["schema"])
        postgres = {"ok": True, "schema": src["schema"], "tables": tables}
    except Exception as exc:  # noqa: BLE001 - shown on the card
        postgres = {"ok": False, "error": str(exc)}
    postgres["dsn"] = re.sub(r"password=\S+", "password=***", re.sub(r"//[^@]*@", "//***@", src["dsn"]))
    postgres["source"] = sources.public(src)
    job = (systems.jobs_for(src) or ["etl_daily_orders"])[0]  # the active source's own pipeline
    last = db.fetch_one("SELECT * FROM app.etl_runs WHERE job = %s ORDER BY id DESC LIMIT 1", (job,))
    return {"postgres": postgres, "services": registry.list_services(),
            "pipeline": {"job": job, "last_run": last},
            "knowledge": store.list_sources()}


@router.post("/services")
def register_service(body: ServiceRegister) -> dict:
    registry.register(body.name, body.base_url)
    return {"ok": True}


@router.put("/services/{name}/chaos")
def set_chaos(name: str, body: Chaos) -> dict:
    registry.set_chaos(name, body.model_dump(exclude_none=True))
    return {"ok": True}


@router.post("/uploads")
async def upload_table(file: UploadFile) -> dict:
    """Load a CSV or Excel file into a new table in the demo database's profiled schema (added sources are
    read-only, so uploads never go there)."""
    name = re.sub(r"[^a-z0-9_]", "_", (file.filename or "upload").rsplit(".", 1)[0].lower())[:40]
    raw = await file.read()
    if file.filename and file.filename.lower().endswith((".xlsx", ".xls")):
        frame = pd.read_excel(io.BytesIO(raw))
    elif file.filename and file.filename.lower().endswith(".csv"):
        frame = pd.read_csv(io.BytesIO(raw))
    else:
        raise HTTPException(400, "upload a .csv or .xlsx file")
    table = f"upload_{name}"
    frame.to_sql(table, create_engine(db.sqlalchemy_url()), schema=get_settings().profile_schema, if_exists="replace", index=False)
    return {"table": table, "rows": len(frame), "columns": list(frame.columns), "schema": get_settings().profile_schema}


@router.post("/demo/reset")
def reset_demo() -> dict:
    try:
        return scenario.reset()
    except ConnectionError as exc:  # a mock API is down: say which one instead of a 500
        raise HTTPException(503, str(exc)) from None
