"""/api/pipelines (runs, jobs, drift guard), /api/demo/carsales, /api/knowledge, /api/settings."""
from fastapi import APIRouter, HTTPException, UploadFile

from app.core import db, llm
from app.demo import carsales
from app.pipeline import guard, runlog, runner
from app.pipeline.jobs import JOBS
from app.rag import store
from app.schemas.requests import LlmSettings, Toggle

router = APIRouter(prefix="/api", tags=["operations"])


@router.get("/pipelines/runs")
def pipeline_runs() -> list[dict]:
    return runlog.latest_runs(20)


@router.get("/pipelines/jobs")
def pipeline_jobs() -> list[dict]:
    """Every watched job with its drift-guard switch, baseline columns and last run."""
    out = []
    for name, job in JOBS.items():
        last = db.fetch_one("SELECT id, status, finished_at FROM app.etl_runs WHERE job = %s ORDER BY id DESC LIMIT 1",
                            (name,))
        out.append({"job": name, "system": job.system, "file": job.source_file, "target": job.target,
                    "guard": guard.enabled(name), "baseline": guard.baseline(name), "last_run": last})
    return out


@router.post("/pipelines/{job}/guard")
def set_guard(job: str, body: Toggle) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    guard.set_enabled(job, body.enabled)
    return {"job": job, "guard": body.enabled}


@router.post("/pipelines/{job}/run")
def run_pipeline(job: str) -> dict:
    try:
        return runner.run(job)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/demo/carsales/reset")
def reset_carsales() -> dict:
    try:
        return carsales.reset()
    except (LookupError, PermissionError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/demo/carsales/vendor-change")
def carsales_vendor_change() -> dict:
    try:
        return carsales.vendor_change()
    except (LookupError, PermissionError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/knowledge")
def knowledge_sources() -> list[dict]:
    return store.list_sources()


@router.get("/knowledge/search")
def knowledge_search(q: str) -> list[dict]:
    return store.search(q, k=5)


@router.post("/knowledge")
async def add_knowledge(file: UploadFile) -> dict:
    if not (file.filename or "").endswith((".md", ".txt")):
        raise HTTPException(400, "upload a .md or .txt file")
    text = (await file.read()).decode(errors="replace")
    return {"chunks": store.add_document(file.filename, text)}


@router.get("/settings")
def read_settings() -> dict:
    return llm.current()


@router.put("/settings")
def update_settings(body: LlmSettings) -> dict:
    llm.runtime["provider"] = body.provider
    if body.model:
        llm.runtime["model"] = body.model
    else:
        llm.runtime.pop("model", None)
    if body.openai_api_key:
        llm.runtime["openai_api_key"] = body.openai_api_key
    return llm.current()
