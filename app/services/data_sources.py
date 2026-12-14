"""Data-source use cases: test a connection, add one, browse a table. All reads go through the MCP server."""
from app.core import sources
from app.mcp_tools.client import mcp_database
from app.profiling.checks import qi
from app.schemas.requests import SourceIn


def _source(body: SourceIn) -> dict:
    return sources.make(body.name, body.host, body.port, body.dbname, body.username, body.password, body.schema_)


async def _tables(src: dict) -> list[dict]:
    async with mcp_database(src) as mcp:
        return await mcp.call("list_tables", schema=src["schema"])


async def test(body: SourceIn) -> dict:
    """Connect through MCP exactly as an investigation would, and list the schema's tables."""
    try:
        tables = await _tables(_source(body))
    except Exception as exc:  # noqa: BLE001 - shown in the form
        return {"ok": False, "error": str(exc)[:300]}
    if not tables:
        return {"ok": False, "error": f"connected, but schema '{body.schema_}' has no tables"}
    return {"ok": True, "tables": tables}


async def add(body: SourceIn, make_active: bool = True) -> dict:
    result = await test(body)
    if result["ok"]:
        result["id"] = sources.add(body.name, body.host, body.port, body.dbname, body.username, body.password,
                                   body.schema_)
        if make_active:
            sources.activate(result["id"])
    return result


async def browse(table: str, limit: int = 50) -> dict:
    """Columns and the first rows of one table in the active source (read-only)."""
    src = sources.active()
    async with mcp_database(src) as mcp:
        names = {t["table"] for t in await mcp.call("list_tables", schema=src["schema"])}
        if table not in names:
            raise LookupError(table)
        meta = await mcp.call("describe_table", schema=src["schema"], table=table)
        fq = f"{qi(src['schema'])}.{qi(table)}"
        rows = await mcp.query(f"SELECT * FROM {fq} LIMIT {int(limit)}")
        total = (await mcp.query(f"SELECT count(*) AS n FROM {fq}"))[0]["n"]
    return {"source": sources.public(src), "table": table, "columns": meta["columns"], "rows": rows, "total": total}
