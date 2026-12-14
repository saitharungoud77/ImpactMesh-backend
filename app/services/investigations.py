"""Investigation use cases: run the agent graph, approve fixes, validate."""
import asyncio
import logging

from app.agents import api_agent, pipeline_agent
from app.agents.database_agent import profile_schema
from app.agents.graph import workflow
from app.core import events, sources, systems
from app.profiling.checks import health_score
from app.rag import store
from app.repositories import investigations as repo
from app.resolution import executor

log = logging.getLogger(__name__)


def _summary(findings: list[dict]) -> dict:
    count = lambda cat: sum(f["affected"] for f in findings if f["category"] == cat)
    # Every system counts: a failed pipeline or failing API lowers the score as much as bad rows do.
    return {"health_score": health_score(findings),
            "issues": len(findings), "duplicates": count("duplicate"), "nulls": count("null"),
            "data_types": count("data_type"), "invalid_formats": count("invalid_format"),
            "orphans": count("orphan"), "api_failures": count("failure") + count("auth"),
            "failed_runs": count("failed_run"),
            "by_severity": {s: sum(1 for f in findings if f["severity"] == s) for s in ("High", "Medium", "Low")}}


async def run(inv_id: str, prompt: str, scope: list[str], source_id: int | None = None) -> None:
    """source_id: investigate this source (scheduled checks); default is the active one."""
    try:
        start = {"inv_id": inv_id, "prompt": prompt, "scope": scope, "findings": [], "stats": {}}
        state = await workflow.ainvoke({**start, "source_id": source_id} if source_id is not None else start)
        fixes, src = state.get("fixes", []), state.get("source") or sources.public(sources.builtin())
        on_source = {x["id"] for x in state["findings"] if x["agent"] == "database"}
        for f in fixes:
            # Added sources are read-only: SQL against them is a suggestion. Pipeline re-runs and API replays act
            # through the client's own pipeline and API, so they stay executable.
            if not src["builtin"] and f["kind"] == "sql" and on_source & set(f["finding_ids"]):
                f["params"]["read_only"] = True
                f["impact"] = f"suggestion only: review, adapt and run it yourself on {src['name']}"
            elif f["kind"] == "sql" and not f["params"].get("ddl"):  # schema changes are not dry-run
                d = executor.dry_run(f["code"])
                f["impact"] = f"dry run: {d['rows']} rows" if d["ok"] else f"dry run failed: {d['error'][:120]}"
        repo.add_fixes(inv_id, fixes)
        report = {"summary": _summary(state["findings"]), "findings": state["findings"],
                  "root_cause": state.get("root_cause"), "stats": state.get("stats"), "scope": state["scope"],
                  "jobs": systems.jobs_for(src),
                  "source": src}
        events.publish(inv_id, "orchestrator", "done", "Investigation complete.")
        repo.finish(inv_id, "completed", report, events.all_events(inv_id))
    except Exception as exc:
        log.exception("investigation %s failed", inv_id)
        events.publish(inv_id, "orchestrator", "error", f"Investigation failed: {exc}")
        repo.finish(inv_id, "failed", None, events.all_events(inv_id))


def approve_and_execute(inv_id: str, fix_id: str, user: str) -> dict:
    fix = repo.fix(fix_id)
    if not fix or fix["investigation_id"] != inv_id:
        raise LookupError(fix_id)
    if fix["status"] == "applied":
        return fix
    if fix["params"].get("read_only"):
        raise PermissionError("this fix is for a read-only data source; run the SQL yourself after review")
    repo.approve(fix_id, user)  # recorded before anything runs
    result = executor.execute(fix)
    repo.set_fix_result(fix_id, "applied" if result["ok"] else "failed", result)
    return repo.fix(fix_id)


def mark_run_by_hand(inv_id: str, fix_id: str, user: str) -> dict:
    """Read-only sources: the reviewer ran the SQL themselves. Recorded as applied by them; the re-scan checks it."""
    fix = repo.fix(fix_id)
    if not fix or fix["investigation_id"] != inv_id:
        raise LookupError(fix_id)
    if not fix["params"].get("read_only"):
        raise PermissionError("only suggestion-only SQL can be marked as run by hand; approve the others")
    repo.approve(fix_id, user)
    repo.set_fix_result(fix_id, "applied", {"ok": True, "note": f"run by hand on the source by {user}"})
    return repo.fix(fix_id)


def _open_penalty(fixes: list[dict], before: dict) -> tuple[int, int]:
    """Fixes still proposed (or failed) are open risks.

    Each lowers the after-fix score by the weight of the worst finding it covers (Medium when it covers none).
    """
    weight = {"High": 9, "Medium": 4, "Low": 1}
    still_open = [fx for fx in fixes if fx["status"] in ("proposed", "failed")]
    penalty = sum(max((weight.get(before[i]["severity"], 1) for i in fx["finding_ids"] if i in before), default=4)
                  for fx in still_open)
    return len(still_open), penalty


def reject(fix_id: str) -> None:
    repo.set_fix_result(fix_id, "rejected", {"ok": False, "note": "rejected by reviewer"})


async def validate(inv_id: str) -> dict:
    """Re-scan after fixes and compare with the original findings."""
    inv = repo.get(inv_id)
    before = {f["id"]: f for f in inv["report"]["findings"]}
    src = sources.get((inv["report"].get("source") or {}).get("id", sources.BUILTIN_ID)) or sources.builtin()
    scope = inv["report"].get("scope") or ["database", "api", "pipeline"]  # re-check only what was investigated
    db_now = (await profile_schema(src["schema"], source=src))[0] if "database" in scope else []
    api_now = (await asyncio.to_thread(api_agent.analyse, systems.services_for(src)))[0] if "api" in scope else []
    etl_now, etl_stats = (await asyncio.to_thread(pipeline_agent.analyse, systems.jobs_for(src))
                          if "pipeline" in scope else ([], {}))
    after = {f["id"]: f for f in db_now + api_now + etl_now}
    flagged = {i for fx in repo.fixes(inv_id) if fx["status"] == "applied" and fx["title"].startswith("Flag")
               for i in fx["finding_ids"]}

    def result(fid: str, f: dict) -> str:
        if fid not in after:
            return "fixed"
        if fid in flagged:
            return "flagged for review"
        return "improved" if after[fid]["affected"] < f["affected"] else "open"

    rows = [{"id": fid, "check": f"{f['source']}: {f['issue']}", "before": f["affected"],
             "after": after[fid]["affected"] if fid in after else 0, "result": result(fid, f)}
            for fid, f in before.items()]
    open_count, penalty = _open_penalty(repo.fixes(inv_id), before)
    validation = {"rows": rows, "health_before": inv["report"]["summary"]["health_score"],
                  "health_after": max(0, health_score(db_now + api_now + etl_now) - penalty),
                  "open_fixes": open_count, "open_penalty": penalty,
                  "pipeline_status": etl_stats.get("last_status", "not checked")}
    repo.set_validation(inv_id, validation)
    return validation


def save_to_knowledge(inv_id: str) -> int:
    inv = repo.get(inv_id)
    rc = inv["report"]["root_cause"] or {}
    applied = [f["title"] for f in repo.fixes(inv_id) if f["status"] == "applied"]
    text = (f"# Incident {inv_id}\n\n## Prompt\n{inv['prompt']}\n\n## Root cause\n{rc.get('narrative', '')}\n\n"
            f"## Resolution\n" + "\n".join(f"- {t}" for t in applied or ["No fixes applied yet."]))
    n = store.add_document(f"incident-{inv_id}.md", text, kind="incident")
    repo.mark_saved(inv_id)
    return n
