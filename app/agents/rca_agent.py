"""Root Cause Analysis agent: correlates pipeline, database and API findings,
cites retrieved knowledge (RAG), and asks the LLM for a short narrative."""
import asyncio
import json
import re

from app.agents.state import InvestigationState
from app.core import llm, systems
from app.core.events import publish
from app.mcp_tools.client import mcp_database
from app.rag import store

AGENT = "rca"
SYSTEM = ("You are a senior reliability engineer. Explain the root cause in 3 to 4 plain sentences, using only the "
          "evidence given. Mention which documents support it. No markdown.")


def _by(findings: list[dict], agent: str, category: str) -> list[dict]:
    return [f for f in findings if f["agent"] == agent and f["category"] == category]


def _keys_sql(keys: list) -> str:
    """A safe IN list: integers as is, simple strings (VINs) quoted; anything else is dropped."""
    ok = [str(k) if isinstance(k, int) else f"'{k}'" for k in keys
          if isinstance(k, int) or (isinstance(k, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,40}", k))]
    return ",".join(ok)


async def correlate(findings: list[dict]) -> tuple[list[dict], set[str]]:
    """Build the causal chain origin -> pipeline -> database -> api from evidence links."""
    chain, used = [], set()
    drift = next(iter(_by(findings, "pipeline", "schema_drift")), None)
    if not drift:
        return chain, used
    meta = drift["meta"]
    run_id, schema, table = meta["run_id"], *meta["target"].split(".")
    key, system = meta.get("key", "order_id"), meta.get("system", "demo")
    chain.append({"layer": "origin", "title": "Vendor file changed its columns",
                  "detail": f"new {meta['unexpected']}, missing {meta['missing']}", "finding_id": drift["id"]})
    failed = next(iter(_by(findings, "pipeline", "failed_run")), None)
    if failed:
        chain.append({"layer": "pipeline", "title": failed["issue"], "detail": failed["meta"]["error"][:160],
                      "finding_id": failed["id"]})
        used |= {drift["id"], failed["id"]}
    for col in meta["missing"]:
        null = next((f for f in _by(findings, "database", "null") if f["source"] == table and f["column"] == col), None)
        in_batch = null and any(b["batch_id"] == run_id for b in null["meta"].get("by_batch", []))
        if not in_batch:
            continue
        chain.append({"layer": "database", "title": f"{null['affected']} rows in {table} have NULL {col}",
                      "detail": f"all loaded by run #{run_id}; no NOT NULL constraint caught it",
                      "finding_id": null["id"]})
        used.add(null["id"])
        src = systems.source_for(system)
        for api in _by(findings, "api", "failure"):
            keys = _keys_sql(api["meta"].get("keys") or [])
            if not keys or not src:
                continue
            async with mcp_database(src) as mcp:  # the pipeline and APIs read this system's database
                hit = (await mcp.query(f"SELECT count(*) AS n FROM {schema}.{table} WHERE {col} IS NULL "
                                       f"AND {key} IN ({keys})"))[0]["n"]
            if hit:
                chain.append({"layer": "api", "title": f"{api['source']} {api['issue']} ({api['affected']} calls)",
                              "detail": f"{hit} of the failed calls are for {table} rows with NULL {col}",
                              "finding_id": api["id"]})
                used.add(api["id"])
    return chain, used


async def run(state: InvestigationState) -> dict:
    inv, findings = state["inv_id"], state.get("findings", [])
    publish(inv, AGENT, "status", "working")
    chain, used = await correlate(findings)
    for step in chain:
        publish(inv, AGENT, "log", f"Linked {step['layer']}: {step['title']}")
    query = " ".join(f"{f['source']} {f['issue']}" for f in findings[:12]) or state["prompt"]
    docs = await asyncio.to_thread(store.search, query, 4)
    publish(inv, AGENT, "log", "RAG retrieved: " + ", ".join(sorted({d["source"] for d in docs})))

    confidence = min(0.97, 0.35 + 0.15 * len(chain) + (0.1 if any("incident" in d["source"] for d in docs) else 0))
    evidence = {"chain": chain, "other_findings": [f"{f['source']}: {f['issue']} ({f['affected']})"
                                                   for f in findings if f["id"] not in used][:10],
                "documents": [f"{d['section']}: {d['text'][:300]}" for d in docs]}
    narrative = await asyncio.to_thread(llm.complete, SYSTEM, json.dumps(evidence, default=str))
    model = llm.current() if narrative else None
    if not narrative:
        narrative = (" → ".join(s["title"] for s in chain) + "." if chain else
                     "No single cause links these findings; each is listed with its own fix.")
    publish(inv, AGENT, "status", "done")
    return {"root_cause": {"chain": chain, "confidence": round(confidence if chain else 0.4, 2),
                           "narrative": narrative, "model": model,
                           "documents": docs, "linked_findings": sorted(used)}}
