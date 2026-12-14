"""/api/custom-pipelines: pipelines made on the Pipelines page, file checks and approved loads."""
import psycopg
from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.auth.guard import actor
from app.core import db, sources
from app.pipeline import defs, inbox, loader, tablemeta
from app.schemas.requests import CustomPipelineIn, LoadDecision

router = APIRouter(prefix="/api/custom-pipelines", tags=["custom pipelines"])


def _bad(exc: Exception) -> HTTPException:
    return HTTPException(404 if isinstance(exc, LookupError) else 400, str(exc))


@router.get("")
def list_pipelines() -> list[dict]:
    return [{**p, "inbox": str(inbox.folder(p["name"]))} for p in defs.list_all()]


@router.get("/tables")
def source_tables(source_id: int) -> list[dict]:
    """Tables and columns of a data source, to fill in the form."""
    try:
        return tablemeta.tables(source_id)
    except (LookupError, psycopg.Error) as exc:
        raise _bad(exc) from exc


@router.post("")
def create(body: CustomPipelineIn) -> dict:
    if not sources.get(body.source_id):
        raise HTTPException(404, "data source not found")
    try:
        return {"id": defs.create(body.name, body.source_id, body.target_table, body.key_column, body.columns,
                                  body.required, body.watch_inbox)}
    except ValueError as exc:
        raise _bad(exc) from exc


@router.delete("/{pipeline_id}")
def delete(pipeline_id: int) -> dict:
    defs.remove(pipeline_id)
    return {"deleted": pipeline_id}


@router.post("/{pipeline_id}/check")
async def check(pipeline_id: int, file: UploadFile) -> dict:
    """Check a file without loading it; returns the upload with its quality report."""
    if not (file.filename or "").lower().endswith((".csv", ".xlsx", ".xls")):
        raise HTTPException(400, "upload a .csv or .xlsx file")
    data = await file.read()
    try:
        row = await run_in_threadpool(loader.check_file, pipeline_id, file.filename, data)
    except (LookupError, ValueError, psycopg.Error) as exc:
        raise _bad(exc) from exc
    row.pop("stored_path", None)
    return row


@router.get("/{pipeline_id}/uploads")
def uploads(pipeline_id: int) -> list[dict]:
    return db.fetch_all("""SELECT id, filename, status, decision, approved_by, result, created_at, decided_at,
                                  report->'rows' AS rows, report->'bad_rows' AS bad_rows
                           FROM app.pipeline_uploads WHERE pipeline_id = %s ORDER BY id DESC LIMIT 20""",
                        (pipeline_id,))


@router.get("/uploads/{upload_id}")
def upload(upload_id: int) -> dict:
    row = db.fetch_one("SELECT * FROM app.pipeline_uploads WHERE id = %s", (upload_id,))
    if not row:
        raise HTTPException(404, "upload not found")
    row.pop("stored_path", None)
    return {**row, "held": loader.held_rows(upload_id)}


@router.post("/uploads/{upload_id}/decide")
async def decide(upload_id: int, body: LoadDecision, request: Request) -> dict:
    if not body.confirm and body.action != "reject":
        raise HTTPException(400, "tick 'I reviewed this data' first")
    try:
        row = await run_in_threadpool(loader.decide, upload_id, body.action, actor(request), body.mapping)
    except (LookupError, ValueError) as exc:
        raise _bad(exc) from exc
    row.pop("stored_path", None)
    return row
