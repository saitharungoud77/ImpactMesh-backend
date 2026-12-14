"""Checks a file for a custom pipeline before anything is loaded.

Pure functions: column matching, then row checks (duplicates, existing rows, empty required values, wrong
formats, unknown references). app.pipeline.loader passes in the database facts they need.
"""
import difflib
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

SAMPLE = 25
INT_RE = re.compile(r"^-?\d+$")
NUM_RE = re.compile(r"^-?\d+(\.\d+)?$")
DATE_IN = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y")
INT_TYPES = ("integer", "bigint", "smallint")
NUM_TYPES = ("numeric", "real", "double precision")
_MIDNIGHT = re.compile(r"(?<=^\d{4}-\d{2}-\d{2}) 00:00:00$")


def _frame(path: Path, nrows: int | None = None) -> pd.DataFrame:
    try:
        if path.suffix.lower() in (".xlsx", ".xls"):
            return pd.read_excel(path, dtype=str, nrows=nrows)
        return pd.read_csv(path, dtype=str, keep_default_na=False, nrows=nrows)
    except (pd.errors.EmptyDataError, ValueError) as exc:
        raise ValueError(f"cannot read {path.name}: {exc}") from exc


def header(path: Path) -> list[str]:
    return [str(c).strip() for c in _frame(path, nrows=0).columns]


def read(path: Path) -> list[dict]:
    """Every value as text; blanks become ''."""
    frame = _frame(path)
    frame = frame.fillna("")
    frame.columns = [str(c).strip() for c in frame.columns]
    # Excel date cells come back as "2024-01-05 00:00:00"; keep just the date.
    return [{k: _MIDNIGHT.sub("", str(v).strip()) for k, v in r.items()} for r in frame.to_dict("records")]


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def match_columns(expected: list[str], found: list[str]) -> dict:
    """Exact matches, case/space-insensitive matches, then likely renames (same position or similar name)."""
    by_norm = {_norm(f): f for f in found}
    auto = {by_norm[_norm(e)]: e for e in expected if e not in found and _norm(e) in by_norm}
    mapped = [auto.get(f, f) for f in found]
    missing = [e for e in expected if e not in mapped]
    new = [f for f in found if auto.get(f, f) not in expected]
    suggestions: dict[str, str] = {}
    for m in missing:
        free = [n for n in new if n not in suggestions]
        if not free:
            break
        pos = expected.index(m)

        def score(n: str, m: str = m, pos: int = pos) -> float:
            same_place = 0.4 if pos < len(found) and found[pos] == n else 0
            return difflib.SequenceMatcher(None, _norm(n), _norm(m)).ratio() + same_place

        best = max(free, key=score)
        if score(best) >= 0.4:
            suggestions[best] = m
    return {"expected": expected, "found": found, "auto": auto, "missing": missing, "new": new,
            "suggestions": suggestions, "ok": not missing}


def _bad_format(value: str, col: dict) -> bool:
    t = col.get("type", "")
    if t in INT_TYPES:
        return not INT_RE.match(value)
    if t in NUM_TYPES:
        return not NUM_RE.match(value)
    if t == "date":
        return _to_date(value) != value
    return bool(col.get("maxlen") and len(value) > col["maxlen"])


def _to_date(value: str) -> str | None:
    for fmt in DATE_IN:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def check(rows: list[dict], key: str, required: list[str], types: dict[str, dict], existing: set[str],
          refs: dict[str, tuple[str, set[str]]]) -> tuple[list[dict], dict[int, list[str]], int]:
    """Returns (issues, reasons per bad row number, rows that update existing data). Row numbers start at 1."""
    reasons: dict[int, list[str]] = {}
    found: dict[str, dict] = {}

    def flag(kind: str, label: str, row_no: int, why: str, sample: str) -> None:
        item = found.setdefault(kind + label, {"kind": kind, "label": label, "count": 0, "rows": [], "sample": []})
        item["count"] += 1
        if len(item["rows"]) < SAMPLE:
            item["rows"].append(row_no)
            item["sample"].append(sample)
        if kind != "existing":
            reasons.setdefault(row_no, []).append(why)

    seen: set[str] = set()
    for n, r in enumerate(rows, start=1):
        i = r.get("_row", n)  # original row number in the file, kept through fixes
        k = r.get(key, "")
        if k and k in seen:
            flag("duplicate", f"Duplicate {key}", i, f"duplicate {key} {k}", k)
        seen.add(k)
        if k and k in existing:
            flag("existing", "Already in the table (will update)", i, "", k)
        for col in required:
            if not r.get(col, ""):
                flag("empty", f"Empty {col}", i, f"{col} is empty", f"row {i}")
        for col, meta in types.items():
            v = r.get(col, "")
            if v and _bad_format(v, meta):
                flag("format", f"Wrong format in {col} (expects {meta['type']})", i,
                     f"{col} '{v}' is not {meta['type']}", v)
        for col, (parent, known) in refs.items():
            v = r.get(col, "")
            if v and v not in known:
                flag("unknown_ref", f"Unknown {col} (not in {parent})", i, f"{col} {v} not found in {parent}", v)
    updates = sum(i["count"] for i in found.values() if i["kind"] == "existing")
    return list(found.values()), reasons, updates


def fix(rows: list[dict], key: str, types: dict[str, dict]) -> list[dict]:
    """Safe automatic fixes: keep the first copy of each key, clean number and date formats."""
    out, seen = [], set()
    for r in rows:
        if r.get(key) and r[key] in seen:
            continue
        seen.add(r.get(key))
        fixed = dict(r)
        for col, meta in types.items():
            v = fixed.get(col, "")
            if not v:
                continue
            if meta.get("type") in INT_TYPES + NUM_TYPES:
                fixed[col] = re.sub(r"[,\s₹$€]", "", v)
            elif meta.get("type") == "date":
                fixed[col] = _to_date(v) or v
        out.append(fixed)
    return out
