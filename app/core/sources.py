"""Data sources the Database agent can investigate (read-only, through MCP).

Source 0 is the built-in demo database from backend/.env. Others are added on the Connect page and kept in
app.data_sources. Exactly one source is active; with none marked active, the demo database is.
"""
from psycopg.conninfo import make_conninfo

from app.core import db
from app.core.config import get_settings

BUILTIN_ID = 0
_PUBLIC = "id, name, host, port, dbname, username, schema_name AS schema, active"


def make(name: str, host: str, port: int, dbname: str, username: str, password: str, schema: str,
         source_id: int = -1) -> dict:
    """A connectable source: the DSN and the one schema the MCP server may read."""
    dsn = make_conninfo(host=host, port=port, dbname=dbname, user=username, password=password)
    return {"id": source_id, "name": name, "schema": schema, "dsn": dsn, "allowed": schema, "builtin": False,
            "dbname": dbname}


def builtin() -> dict:
    s = get_settings()
    return {"id": BUILTIN_ID, "name": "Demo database", "schema": s.profile_schema, "dsn": s.database_url,
            "allowed": s.mcp_allowed_schemas, "builtin": True, "dbname": None}


def _from_row(r: dict) -> dict:
    return make(r["name"], r["host"], r["port"], r["dbname"], r["username"], r["password"], r["schema_name"], r["id"])


def get(source_id: int) -> dict | None:
    if source_id == BUILTIN_ID:
        return builtin()
    row = db.fetch_one("SELECT * FROM app.data_sources WHERE id = %s", (source_id,))
    return _from_row(row) if row else None


def active() -> dict:
    row = db.fetch_one("SELECT * FROM app.data_sources WHERE active")
    return _from_row(row) if row else builtin()


def public(src: dict) -> dict:
    """What may leave the backend: never the DSN or password."""
    return {k: src.get(k) for k in ("id", "name", "schema", "builtin", "dbname")}


def list_all() -> list[dict]:
    rows = db.fetch_all(f"SELECT {_PUBLIC} FROM app.data_sources ORDER BY id")
    demo = {"id": BUILTIN_ID, "name": "Demo database", "host": None, "port": None, "dbname": None, "username": None,
            "schema": get_settings().profile_schema, "active": not any(r["active"] for r in rows), "builtin": True}
    return [demo] + [{**r, "builtin": False} for r in rows]


def add(name: str, host: str, port: int, dbname: str, username: str, password: str, schema: str) -> int:
    row = db.fetch_one("""INSERT INTO app.data_sources (name, host, port, dbname, username, password, schema_name)
                          VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                       (name, host, port, dbname, username, password, schema))
    return row["id"]


def activate(source_id: int) -> None:
    """Source 0 clears every flag, which makes the demo database active again."""
    db.execute("UPDATE app.data_sources SET active = (id = %s)", (source_id,))


def remove(source_id: int) -> None:
    db.execute("DELETE FROM app.data_sources WHERE id = %s", (source_id,))
