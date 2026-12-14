"""Facts about a target table that the file check needs, read with the data source's own login:
tables and columns, column types, foreign keys, which keys already exist, which parent values exist.
"""
import psycopg
from psycopg import sql

from app.core import sources


def _conn(source_id: int) -> tuple[psycopg.Connection, str]:
    src = sources.get(source_id)
    if not src:
        raise LookupError("data source not found")
    schema = src["schema"].split(",")[0].strip()  # the demo source may list several schemas; use the first
    return psycopg.connect(src["dsn"]), schema


def tables(source_id: int) -> list[dict]:
    conn, schema = _conn(source_id)
    with conn:
        rows = conn.execute("""SELECT table_name, column_name, data_type, is_nullable = 'YES'
                               FROM information_schema.columns WHERE table_schema = %s
                               ORDER BY table_name, ordinal_position""", (schema,)).fetchall()
    out: dict[str, list] = {}
    for table, col, typ, nullable in rows:
        out.setdefault(table, []).append({"name": col, "type": typ, "nullable": nullable})
    return [{"table": t, "columns": c} for t, c in out.items()]


def columns(source_id: int, table: str) -> dict[str, dict]:
    conn, schema = _conn(source_id)
    with conn:
        rows = conn.execute("""SELECT column_name, data_type, character_maximum_length FROM information_schema.columns
                               WHERE table_schema = %s AND table_name = %s""", (schema, table)).fetchall()
    return {c: {"type": t, "maxlen": n} for c, t, n in rows}


def foreign_keys(source_id: int, table: str) -> dict[str, tuple[str, str]]:
    """column -> (parent table, parent column)."""
    conn, schema = _conn(source_id)
    with conn:
        rows = conn.execute("""SELECT kcu.column_name, ccu.table_name, ccu.column_name
                               FROM information_schema.table_constraints tc
                               JOIN information_schema.key_column_usage kcu
                                 ON kcu.constraint_name = tc.constraint_name AND kcu.table_schema = tc.table_schema
                               JOIN information_schema.constraint_column_usage ccu
                                 ON ccu.constraint_name = tc.constraint_name
                               WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = %s
                                 AND tc.table_name = %s""", (schema, table)).fetchall()
    return {c: (pt, pc) for c, pt, pc in rows}


def existing_values(source_id: int, table: str, column: str, values: list[str]) -> set[str]:
    """Which of these values already exist in table.column (compared as text)."""
    if not values:
        return set()
    conn, schema = _conn(source_id)
    q = sql.SQL("SELECT DISTINCT {c}::text FROM {s}.{t} WHERE {c}::text = ANY(%s)").format(
        c=sql.Identifier(column), s=sql.Identifier(schema), t=sql.Identifier(table))
    with conn:
        return {r[0].strip() for r in conn.execute(q, (list(set(values)),)).fetchall()}
