"""Resolution agent: turns findings into proposed fixes. Proposals are stored with
status "proposed"; nothing runs until a person approves each one."""
from app.agents.state import InvestigationState
from app.core.events import publish
from app.profiling.checks import EMAIL_RE
from app.resolution import builders as b

AGENT = "resolution"


def propose(findings: list[dict], linked: set[str]) -> list[dict]:
    fixes: list[dict] = []
    drift = next((f for f in findings if f["category"] == "schema_drift"), None)
    if drift:
        related = [f for f in findings if f["id"] in linked and f["agent"] in ("database", "pipeline") and f is not drift]
        fixes.append(b.pipeline_alias(drift, related))
    for f in findings:
        cat, agent = f["category"], f["agent"]
        if agent == "database":
            if cat == "duplicate":
                fixes.append(b.dedupe(f))
            elif cat == "invalid_format":
                fixes.append(b.flag_for_review(f, f"trim({f['column']}) !~ '{EMAIL_RE}'", "invalid email format"))
            elif cat == "orphan":
                fixes.append(b.flag_for_review(f, f"{f['column']} NOT IN (SELECT {f['meta'].get('parent_pk', 'id')} FROM {b.table(f, f['meta']['parent'])})",
                                               f"no matching {f['meta']['parent']} row"))
            elif cat == "data_type":
                fixes.append(b.price_to_numeric(f))
            elif cat == "null" and f["id"] in linked:
                fixes.append(b.key_constraints(f))
            elif cat == "null" and f["meta"].get("type") == "text":
                fixes.append(b.fill_default(f))
            elif cat == "null":
                fixes.append(b.flag_for_review(f, f"{f['column']} IS NULL", "missing value"))
        elif agent == "api" and cat == "failure" and f["id"] in linked:
            fixes.append(b.api_replay(f))
        elif agent == "api":
            fixes.append(b.advice(f, {"auth": "Check the client token rotation; requests arrive without a valid token.",
                                      "latency": "Profile the slow endpoint and add a timeout and cache upstream.",
                                      "contract": "Restore the missing response field or version the API."}
                                  .get(cat, "Investigate the failing endpoint with the owning team.")))
    return sorted(fixes, key=lambda x: x["seq"])


def run(state: InvestigationState) -> dict:
    inv = state["inv_id"]
    publish(inv, AGENT, "status", "working")
    fixes = propose(state.get("findings", []), set(state.get("root_cause", {}).get("linked_findings", [])))
    for f in fixes:
        publish(inv, AGENT, "log", f"Proposed {f['kind']}: {f['title']}")
    publish(inv, AGENT, "log", f"{len(fixes)} fixes waiting for human approval. Nothing has been executed.")
    publish(inv, AGENT, "status", "done")
    return {"fixes": fixes}
