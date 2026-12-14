"""PostgreSQL access for the platform's own tables (schema "app").

Client data is never read from here by the Database agent: it goes through MCP.
"""
import json as _json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from typing import Any

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.core.config import get_settings

_pool: ConnectionPool | None = None
_dumps = partial(_json.dumps, default=str)


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(get_settings().database_url, min_size=1, max_size=10,
                               kwargs={"row_factory": dict_row, "autocommit": False}, open=True)
    return _pool


@contextmanager
def tx() -> Iterator[Any]:
    """A connection inside one transaction: committed on success, rolled back on error."""
    with pool().connection() as conn:
        yield conn


def fetch_all(sql: str, params: Any = None) -> list[dict]:
    with tx() as conn:
        return conn.execute(sql, params).fetchall()


def fetch_one(sql: str, params: Any = None) -> dict | None:
    with tx() as conn:
        return conn.execute(sql, params).fetchone()


def execute(sql: str, params: Any = None) -> int:
    with tx() as conn:
        return conn.execute(sql, params).rowcount


def json(value: Any) -> Jsonb:
    """JSONB parameter; dates and decimals are stored as strings."""
    return Jsonb(value, dumps=_dumps)


def sqlalchemy_url() -> str:
    """DATABASE_URL in SQLAlchemy form, for pandas uploads."""
    return re.sub(r"^postgresql(\+\w+)?://", "postgresql+psycopg://", get_settings().database_url)


def close_pool() -> None:
    if _pool is not None:
        _pool.close()
