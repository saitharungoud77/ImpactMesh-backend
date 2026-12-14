"""Pipeline Monitoring agent: failed runs, schema drift, paused runs, missing files, late data.

It watches the jobs that belong to the investigated source (app.core.systems)."""
from datetime import UTC, datetime

from app.agents.state import InvestigationState
from app.core import db, sources, systems
from app.core.events import publish
from app.pipeline import defs, runlog
from app.pipeline.jobs import JOBS

AGENT = "pipeline"
SLA_HOURS = 26


def _finding(name: str, category: str, issue: str, severity: str, affected: int, sample: list, **meta) -> dict:
    """name: the job; meta may itself carry "job" (schema drift), so the parameter has another name."""
    return {"id": f"etl:{name}:{category}", "agent": AGENT, "source": name, "column": None, "category": category,
            "issue": issue, "severity": severity, "affected": affected, "sample": sample[:5], "meta": meta}


def _job(name: str) -> tuple[list[dict], dict]:
    job, findings = JOBS.get(name) or defs.as_job(name), []
    if not job:
        return [], {"runs": 0, "last_status": None}
    runs = db.fetch_all("SELECT * FROM app.etl_runs WHERE job = %s ORDER BY id DESC LIMIT 20", (name,))
    last = runs[0] if runs else None
    if not job.source_file:  # custom pipeline: a checked file may be waiting for review
        up = db.fetch_one("""SELECT u.id, u.filename, u.report FROM app.pipeline_uploads u
                             JOIN app.custom_pipelines p ON p.id = u.pipeline_id
                             WHERE p.name = %s AND u.status = 'waiting' ORDER BY u.id DESC LIMIT 1""", (name,))
        bad = up["report"]["bad_rows"] if up else 0
        if bad or (up and not up["report"]["columns"]["ok"]):
            findings.append(_finding(name, "file_waiting", f"{up['filename']} is waiting for review: {bad} rows with "
                                     "issues", "Medium", bad, up["report"]["issues"][:5], upload_id=up["id"]))
    if job.source_file and not runlog.source_path(job).exists():  # custom pipelines get files by upload
        findings.append(_finding(name, "missing_file", f"Source file {job.source_file} is missing", "High", 1, []))
    if last and last["status"] == "blocked":
        findings.append(_finding(name, "drift_blocked", f"Run #{last['id']} paused by the drift guard (nothing loaded)",
                                 "Medium", 1, [last["schema_diff"] or {}], run_id=last["id"], error=last["error"]))
    if last and last["status"] == "failed":
        step = next((s for s in last["steps"] if s["status"] == "failed"), {})
        findings.append(_finding(name, "failed_run", f"Run #{last['id']} failed at {step.get('step', '?')}", "High",
                                 1, [step], run_id=last["id"], error=last["error"], rows_loaded=last["rows_loaded"]))
        diff = last["schema_diff"] or {}
        if diff.get("missing") or diff.get("unexpected"):
            findings.append(_finding(name, "schema_drift",
                                     f"Schema drift: missing {diff.get('missing')}, new {diff.get('unexpected')}",
                                     "High", len(diff.get("missing", [])), [diff], run_id=last["id"], job=name,
                                     missing=diff.get("missing", []), unexpected=diff.get("unexpected", []),
                                     target=job.target, key=job.key, system=job.system))
    ok = next((r for r in runs if r["status"] == "success"), None)
    late = runs and (not ok or (datetime.now(UTC) - ok["finished_at"]).total_seconds() > SLA_HOURS * 3600)
    if late and job.source_file:  # daily built-in feeds only; custom pipelines run when a file is approved
        findings.append(_finding(name, "late_data", f"No successful load in the last {SLA_HOURS} h", "Medium", 1, []))
    return findings, {"runs": len(runs), "last_status": last["status"] if last else None}


def analyse(jobs: list[str] | None = None) -> tuple[list[dict], dict]:
    """Findings for the given jobs (default: the demo job). Stats describe the first job."""
    findings, stats = [], {}
    for i, name in enumerate(jobs or ["etl_daily_orders"]):
        f, s = _job(name)
        findings += f
        stats = stats if i else {**s, "job": name}
    return findings, stats


def run(state: InvestigationState) -> dict:
    if "pipeline" not in state["scope"]:
        return {}
    inv = state["inv_id"]
    jobs = systems.jobs_for(sources.get(state["source"]["id"]) or sources.builtin())
    publish(inv, AGENT, "status", "working")
    findings, stats = analyse(jobs)
    publish(inv, AGENT, "log", f"Inspected {stats.get('runs', 0)} runs of {', '.join(jobs)}. "
                               f"Last status: {stats.get('last_status')}.")
    for f in findings:
        publish(inv, AGENT, "log", f"{f['source']}: {f['issue']}", finding_id=f["id"], severity=f["severity"])
    publish(inv, AGENT, "status", "done")
    return {"findings": findings, "stats": {AGENT: stats}}
