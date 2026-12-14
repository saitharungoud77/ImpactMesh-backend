"""Deterministic data-quality checks. Each check builds SQL, runs it through MCP
and returns findings. No LLM is involved in detection."""
from collections.abc import Awaitable, Callable

Query = Callable[[str], Awaitable[list[dict]]]

EMAIL_RE = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$"
NUMERIC_RE = r"^\s*-?[0-9]+([.,][0-9]+)?\s*$"
NULLABLE_BY_DESIGN = {"merged_into"}
# Digits stored as text on purpose (leading zeros, never used in maths): not a wrong type.
TEXT_BY_DESIGN = ("phone", "mobile", "zip", "pin", "postal", "code", "vin", "account", "aadhaar", "pan")


def qi(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def finding(table: str, column: str | None, category: str, issue: str, severity: str, affected: int,
            sample: list[dict], **meta) -> dict:
    return {"id": f"db:{table}:{column or '-'}:{category}", "agent": "database", "source": table,
            "column": column, "category": category, "issue": issue, "severity": severity,
            "affected": affected, "sample": sample[:5], "meta": meta}


async def duplicates(q: Query, fq: str, table: str, cols: dict) -> list[dict]:
    out = []
    active = "AND merged_into IS NULL" if "merged_into" in cols else ""
    for col in (c for c in cols if "email" in c):
        norm = f"lower(trim({qi(col)}))"
        n = (await q(f"SELECT count(*) - count(DISTINCT {norm}) AS n FROM {fq} WHERE {qi(col)} IS NOT NULL {active}"))[0]["n"]
        if n:
            sample = await q(f"SELECT {norm} AS value, count(*) AS copies FROM {fq} WHERE {qi(col)} IS NOT NULL {active} "
                             f"GROUP BY 1 HAVING count(*) > 1 ORDER BY 2 DESC, 1 LIMIT 5")
            out.append(finding(table, col, "duplicate", f"Duplicate {col}", "High", n, sample))
    return out


async def invalid_emails(q: Query, fq: str, table: str, cols: dict) -> list[dict]:
    out = []
    for col in (c for c in cols if "email" in c):
        where = f"{qi(col)} IS NOT NULL AND trim({qi(col)}) !~ '{EMAIL_RE}'"
        n = (await q(f"SELECT count(*) AS n FROM {fq} WHERE {where}"))[0]["n"]
        if n:
            sample = await q(f"SELECT * FROM {fq} WHERE {where} LIMIT 5")
            out.append(finding(table, col, "invalid_format", f"Invalid {col} format", "Medium", n, sample))
    return out


async def nulls(q: Query, fq: str, table: str, cols: dict) -> list[dict]:
    out = []
    for col, meta in cols.items():
        if not meta["nullable"] or col in NULLABLE_BY_DESIGN:
            continue
        n = (await q(f"SELECT count(*) AS n FROM {fq} WHERE {qi(col)} IS NULL"))[0]["n"]
        if not n:
            continue
        extra = {}
        if "batch_id" in cols:
            extra["by_batch"] = await q(f"SELECT batch_id, count(*) AS n FROM {fq} WHERE {qi(col)} IS NULL "
                                        f"GROUP BY 1 ORDER BY 2 DESC")
        sample = await q(f"SELECT * FROM {fq} WHERE {qi(col)} IS NULL LIMIT 5")
        severity = "High" if col.endswith("_id") else "Medium"
        out.append(finding(table, col, "null", f"NULL {col}", severity, n, sample, **extra))
    return out


async def text_numbers(q: Query, fq: str, table: str, cols: dict) -> list[dict]:
    """TEXT columns whose values are all numbers: wrong type, and comma decimals cannot be cast."""
    out = []
    for col, meta in cols.items():
        if meta["type"] not in ("text", "character varying") or any(w in col.lower() for w in TEXT_BY_DESIGN):
            continue
        r = (await q(f"SELECT count(*) AS total, count(*) FILTER (WHERE {qi(col)} ~ '{NUMERIC_RE}') AS numeric, "
                     f"count(*) FILTER (WHERE {qi(col)} LIKE '%,%') AS comma FROM {fq} WHERE {qi(col)} IS NOT NULL"))[0]
        if r["total"] and r["numeric"] == r["total"]:
            sample = await q(f"SELECT * FROM {fq} WHERE {qi(col)} LIKE '%,%' LIMIT 5")
            out.append(finding(table, col, "data_type", f"Incorrect {col} type (TEXT holds numbers)", "Medium",
                               r["comma"] or r["total"], sample, total_rows=r["total"], comma_decimals=r["comma"]))
    return out


async def orphan_keys(q: Query, fq: str, table: str, cols: dict, schema: str, pks: dict[str, str | None],
                      fks: list[str]) -> list[dict]:
    """*_id columns: count values that point at no parent row (a NOT VALID foreign key keeps old ones).
    pks maps each table to its primary-key column (id in the demo, customer_id and so on elsewhere)."""
    out = []
    for col in cols:
        parent = col.removesuffix("_id") + "s"
        pk = pks.get(parent)
        if not col.endswith("_id") or not pk or parent == table:
            continue
        pfq = f"{qi(schema)}.{qi(parent)}"
        base = (f"FROM {fq} t LEFT JOIN {pfq} p ON p.{qi(pk)} = t.{qi(col)} "
                f"WHERE t.{qi(col)} IS NOT NULL AND p.{qi(pk)} IS NULL")
        n = (await q(f"SELECT count(*) AS n {base}"))[0]["n"]
        if n:
            sample = await q(f"SELECT t.* {base} LIMIT 5")
            out.append(finding(table, col, "orphan", f"{col} points at missing {parent}" + ("" if col in fks else " (no foreign key)"), "High",
                               n, sample, parent=parent, parent_pk=pk))
    return out


def health_score(findings: list[dict]) -> int:
    weights = {"High": 9, "Medium": 4, "Low": 1}
    return max(0, 100 - sum(weights.get(f["severity"], 1) for f in findings))
