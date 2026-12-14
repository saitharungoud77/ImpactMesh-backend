"""API Health agent: reads request logs, validates responses against each
service's OpenAPI contract, and flags failures, auth errors and latency."""
import jsonschema

from app.agents.state import InvestigationState
from app.core import db, sources, systems
from app.core.config import get_settings
from app.core.events import publish
from app.services import registry

AGENT = "api"


def _finding(service: str, category: str, issue: str, severity: str, affected: int, sample: list, **meta) -> dict:
    return {"id": f"api:{service}:{category}:{meta.get('path', '')}", "agent": AGENT, "source": service,
            "column": None, "category": category, "issue": issue, "severity": severity, "affected": affected,
            "sample": sample[:5], "meta": meta}


def _key(body: dict | None) -> int | str | None:
    """The business key a request carries: order_id (payments) or vin (inventory quotes)."""
    body = body or {}
    return body.get("order_id", body.get("vin"))


def _response_schema(spec: dict, method: str, path: str) -> dict | None:
    """The 200 response schema for a logged path, with $refs resolvable against the spec."""
    for tmpl, ops in spec.get("paths", {}).items():
        prefix = tmpl.split("{")[0]
        if (tmpl == path or ("{" in tmpl and path.startswith(prefix))) and method.lower() in ops:
            schema = ops[method.lower()].get("responses", {}).get("200", {}) \
                .get("content", {}).get("application/json", {}).get("schema")
            return {**schema, "components": spec.get("components", {})} if schema else None
    return None


def _contract_violations(svc: dict, logs: list[dict]) -> list[dict]:
    spec = registry.openapi(svc["base_url"])
    if not spec:
        return []
    bad: dict[str, list] = {}
    for row in (r for r in logs if r["status"] < 300 and r["response_body"] is not None):
        schema = _response_schema(spec, row["method"], row["path"])
        if not schema:
            continue
        errors = list(jsonschema.Draft202012Validator(schema).iter_errors(row["response_body"]))
        for err in errors:
            bad.setdefault(err.message, []).append({"log_id": row["id"], "path": row["path"]})
    return [_finding(svc["name"], "contract", f"Response breaks OpenAPI contract: {msg}", "Medium", len(rows),
                     rows) for msg, rows in bad.items()]


def analyse(service_names: list[str] | None = None) -> tuple[list[dict], dict]:
    slo = get_settings().latency_slo_ms
    findings, total = [], 0
    for svc in registry.list_services():
        if service_names and svc["name"] not in service_names:
            continue
        logs = db.fetch_all("""SELECT * FROM app.api_request_log l WHERE service = %s AND replay_of IS NULL
                               AND created_at > now() - interval '24 hours'
                               AND NOT EXISTS (SELECT 1 FROM app.api_request_log r  -- resolved by a replay
                                               WHERE r.replay_of = l.id AND r.status < 400)
                               ORDER BY id""", (svc["name"],))
        total += len(logs)
        groups: dict[tuple, list] = {}
        for r in logs:
            if r["status"] >= 400:
                groups.setdefault((r["method"], r["path"].rstrip("0123456789"), r["status"]), []).append(r)
        for (method, path, status), rows in groups.items():
            kind = "auth" if status in (401, 403) else "failure"
            sample = [{"log_id": r["id"], "status": r["status"], "request": r["request_body"],
                       "response": r["response_body"]} for r in rows]
            findings.append(_finding(svc["name"], kind, f"{method} {path} → {status}",
                                     "High" if status >= 500 or kind == "auth" else "Medium", len(rows), sample,
                                     path=path, status=status, log_ids=[r["id"] for r in rows],
                                     keys=[_key(r["request_body"]) for r in rows]))
        slow = sorted(r["latency_ms"] for r in logs)
        p95 = slow[int(len(slow) * 0.95) - 1] if slow else 0
        if p95 > slo:
            findings.append(_finding(svc["name"], "latency", f"p95 latency {p95} ms (SLO {slo} ms)", "Medium",
                                     sum(1 for x in slow if x > slo), [], p95=p95))
        findings += _contract_violations(svc, logs)
    return findings, {"requests": total}


def run(state: InvestigationState) -> dict:
    if "api" not in state["scope"]:
        return {}
    inv = state["inv_id"]
    names = systems.services_for(sources.get(state["source"]["id"]) or sources.builtin())
    publish(inv, AGENT, "status", "working")
    findings, stats = analyse(names)
    publish(inv, AGENT, "log", f"Read {stats['requests']} logged requests to {', '.join(names)} "
                               "and checked responses against OpenAPI.")
    for f in findings:
        publish(inv, AGENT, "log", f"{f['source']}: {f['affected']} × {f['issue']}", finding_id=f["id"],
                severity=f["severity"])
    publish(inv, AGENT, "status", "done")
    return {"findings": findings, "stats": {AGENT: stats}}
