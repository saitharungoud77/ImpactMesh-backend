"""Database Intelligence agent: profiles the client schema through the MCP server."""
from app.agents.state import InvestigationState
from app.core import sources
from app.core.events import publish
from app.mcp_tools.client import mcp_database
from app.profiling import checks

AGENT = "database"


async def profile_schema(schema: str, inv_id: str | None = None, source: dict | None = None) -> tuple[list[dict], dict]:
    """Run every check on every table. Used by the agent and by post-fix validation."""
    say = (lambda text, **d: publish(inv_id, AGENT, "log", text, **d)) if inv_id else (lambda *a, **k: None)
    findings: list[dict] = []
    async with mcp_database(source) as mcp:
        tables = [t["table"] for t in await mcp.call("list_tables", schema=schema)]
        say(f"MCP connected (read-only). {len(tables)} tables in schema {schema}: {', '.join(tables)}")
        rows = 0
        metas = {t: await mcp.call("describe_table", schema=schema, table=t) for t in tables}
        pks = {t: (m["primary_key"] or [None])[0] for t, m in metas.items()}
        for table in tables:
            meta = metas[table]
            cols = {c["name"]: c for c in meta["columns"]}
            fq = f"{checks.qi(schema)}.{checks.qi(table)}"
            try:
                rows += (await mcp.query(f"SELECT count(*) AS n FROM {fq}"))[0]["n"]
                if not meta["primary_key"]:
                    findings.append(checks.finding(table, None, "schema", "Table has no primary key", "High", 0, []))
                for check in (checks.duplicates, checks.invalid_emails, checks.nulls, checks.text_numbers):
                    findings += await check(mcp.query, fq, table, cols)
                findings += await checks.orphan_keys(mcp.query, fq, table, cols, schema, pks, meta["foreign_keys"])
            except RuntimeError as exc:  # one failing check skips this table instead of ending the investigation
                say(f"{table}: some checks skipped ({str(exc)[:160]})")
            for f in (f for f in findings if f["source"] == table):
                f["meta"].update(pk=(meta["primary_key"] or [None])[0], type=cols.get(f["column"] or "", {}).get("type"),
                                 schema=schema)
                say(f"{table}: {f['affected']} rows · {f['issue']}", finding_id=f["id"], severity=f["severity"])
    return findings, {"tables": len(tables), "rows": rows, "mcp_calls": mcp.calls}


async def run(state: InvestigationState) -> dict:
    if "database" not in state["scope"]:
        return {}
    inv = state["inv_id"]
    publish(inv, AGENT, "status", "working")
    src = sources.get(state["source"]["id"]) or sources.builtin()
    findings, stats = await profile_schema(src["schema"], inv, src)
    publish(inv, AGENT, "status", "done", text_detail=f"{len(findings)} issues")
    return {"findings": findings, "stats": {AGENT: stats}}
