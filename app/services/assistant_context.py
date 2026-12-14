"""What the assistant knows about the screen the user is on: the page and the investigation shown there.

Gives the model the problems found, the root cause, each fix with its status and who approved it, and the
re-scan result, so it can explain problems and next steps for exactly what the user is looking at.
"""
import json

from app.repositories import investigations as inv_repo

PAGES = {
    "connect": "Connect (data sources, linked APIs and pipelines, scenario resets)",
    "pipelines": "Data Quality (pipelines that check each file before it loads; a person approves the load)",
    "command": "Command Center (write the problem, choose agents, start an investigation)",
    "investigation": "Live Investigation (agents working step by step)",
    "report": "Report (root cause, health score, all issues)",
    "fix": "Fix & Validate (problem -> solution -> approval for each fix, then re-scan)",
    "monitoring": "Monitoring (scheduled checks, drift guard, alerts)",
    "history": "History (past investigations)",
    "settings": "Settings (AI model)",
    "users": "Users (accounts and roles)",
}


def page_line(page: str | None) -> str:
    return f"The user is on: {PAGES.get(page or '', page or 'an app page')}."


def investigation(inv_id: str | None) -> str:
    """The shown investigation (or the latest one) as compact facts; empty when there is none."""
    inv = inv_repo.get(inv_id) if inv_id else None
    if not inv:
        latest = inv_repo.list_all()[:1]
        inv = inv_repo.get(latest[0]["id"]) if latest else None
    if not inv or not inv.get("report"):
        return ""
    report, rc = inv["report"], inv["report"].get("root_cause") or {}
    source = (report.get("source") or {}).get("name", "?")
    first = (f"Investigation {inv['id']} on {source}: \"{inv['prompt']}\" (status {inv['status']}, "
             f"health score when found {report['summary'].get('health_score')}).")
    lines = [first]
    if rc:
        chain = " -> ".join(step["title"] for step in rc.get("chain", []))
        lines.append(f"Root cause (confidence {round(rc.get('confidence', 0) * 100)}%): {chain}.")
    lines.append("Problems found:")
    for f in report.get("findings", [])[:25]:
        lines.append(f"- [{f['id']}] {f['agent']} · {f['source']}{'.' + f['column'] if f.get('column') else ''}: "
                     f"{f['issue']} ({f['severity']}, {f['affected']} affected)")
    lines.append("Fixes:")
    for fx in inv_repo.fixes(inv["id"]):
        read_only = fx["params"].get("read_only")
        kind = "suggestion only (read-only source: run it yourself, then Mark as done)" if read_only else fx["kind"]
        who = f", by {fx['approved_by']}" if fx.get("approved_by") else ""
        lines.append(f"- {fx['seq']}. {fx['title']} [{kind}] status {fx['status']}{who}; "
                     f"solves {', '.join(fx['finding_ids']) or 'nothing directly (prevention)'}")
    v = inv.get("validation")
    if v:
        lines.append(f"Re-scan: health {v['health_before']} -> {v['health_after']}, open fixes "
                     f"{v.get('open_fixes', 0)} (-{v.get('open_penalty', 0)}), pipeline {v['pipeline_status']}; "
                     + json.dumps({r['check']: r['result'] for r in v['rows']})[:1500])
    else:
        lines.append("Not re-scanned yet.")
    return "\n".join(lines)
