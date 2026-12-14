"""PostgreSQL MCP server (stdio). Read-only access to approved schemas only.

Run standalone:  python -m app.mcp_tools.server
"""
import json
import re

import psycopg
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from psycopg.rows import dict_row

from app.core.config import get_settings

server = MCPServer("impactmesh-postgres", log_level="WARNING")
_READ_ONLY = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)
_FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|truncate|grant|copy|call)\b", re.IGNORECASE)


def _query(sql: str, params: tuple | None = None) -> list[dict]:
    with psycopg.connect(get_settings().database_url, row_factory=dict_row) as conn:
        conn.read_only = True
        conn.execute("SET statement_timeout = '10s'")
        return conn.execute(sql, params).fetchmany(500)


def _check_schema(schema: str) -> None:
    if schema not in get_settings().allowed_schemas:
        raise ToolError(f"schema '{schema}' is not approved for this connection")


@server.tool()
def list_tables(schema: str = "crm") -> str:
    """List tables in an approved schema with their row estimates."""
    _check_schema(schema)
    rows = _query("""SELECT c.relname AS table, c.reltuples::bigint AS approx_rows
                     FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                     WHERE n.nspname = %s AND c.relkind = 'r' ORDER BY 1""", (schema,))
    return json.dumps(rows)


@server.tool()
def describe_table(schema: str, table: str) -> str:
    """Columns, primary key and foreign keys of one table."""
    _check_schema(schema)
    cols = _query("""SELECT column_name AS name, data_type AS type, is_nullable = 'YES' AS nullable
                     FROM information_schema.columns WHERE table_schema = %s AND table_name = %s
                     ORDER BY ordinal_position""", (schema, table))
    keys = _query("""SELECT tc.constraint_type AS kind, kcu.column_name AS column
                     FROM information_schema.table_constraints tc
                     JOIN information_schema.key_column_usage kcu
                       ON kcu.constraint_name = tc.constraint_name AND kcu.table_schema = tc.table_schema
                     WHERE tc.table_schema = %s AND tc.table_name = %s
                       AND tc.constraint_type IN ('PRIMARY KEY', 'FOREIGN KEY')""", (schema, table))
    return json.dumps({
        "columns": cols,
        "primary_key": [k["column"] for k in keys if k["kind"] == "PRIMARY KEY"],
        "foreign_keys": [k["column"] for k in keys if k["kind"] == "FOREIGN KEY"],
    })


@server.tool()
def run_readonly_query(sql: str) -> str:
    """Run one SELECT in a read-only transaction (max 500 rows, 10 s timeout)."""
    if not _READ_ONLY.match(sql) or _FORBIDDEN.search(sql) or ";" in sql.strip().rstrip(";"):
        raise ToolError("only a single SELECT/WITH statement is allowed")
    return json.dumps(_query(sql), default=str)


if __name__ == "__main__":
    server.run()
