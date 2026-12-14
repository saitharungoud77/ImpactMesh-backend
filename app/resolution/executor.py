"""Runs an approved fix. Callers must have recorded the approval first."""
import httpx

from app.core import db
from app.pipeline import runner
from app.services import registry


class DryRun(Exception):
    """Raised inside a transaction to roll it back after counting rows."""


def _run_statements(conn, sql: str) -> int:
    """Run statements one by one (fix SQL has no ';' inside literals); sum DML row counts."""
    counts = [conn.execute(s).rowcount for s in sql.split(";\n") if s.strip()]
    return sum(c for c in counts if c > 0)


def dry_run(sql: str) -> dict:
    """Execute SQL in a transaction that is always rolled back; report affected rows."""
    try:
        with db.tx() as conn:
            raise DryRun(_run_statements(conn, sql))
    except DryRun as done:
        return {"ok": True, "rows": done.args[0]}
    except Exception as exc:  # noqa: BLE001 - shown to the reviewer
        return {"ok": False, "error": str(exc)}


def _sql(fix: dict) -> dict:
    with db.tx() as conn:
        return {"ok": True, "rows": _run_statements(conn, fix["code"])}


def _pipeline(fix: dict) -> dict:
    job = fix["params"].get("job", "etl_daily_orders")
    runner.add_aliases(job, fix["params"]["aliases"])
    run = runner.run(job)
    return {"ok": run["status"] == "success", "run": run}


def _api_replay(fix: dict) -> dict:
    svc = next(s for s in registry.list_services() if s["name"] == fix["params"]["service"])
    logs = db.fetch_all("SELECT * FROM app.api_request_log WHERE id = ANY(%s) ORDER BY id", (fix["params"]["log_ids"],))
    statuses: dict[int, int] = {}
    with httpx.Client(base_url=svc["base_url"], timeout=10) as client:
        for log in logs:
            r = client.request(log["method"], log["path"], json=log["request_body"],
                               headers={"X-Replay-Of": str(log["id"]), "Authorization": "Bearer demo"})
            statuses[r.status_code] = statuses.get(r.status_code, 0) + 1
    return {"ok": set(statuses) <= {200}, "replayed": len(logs), "statuses": statuses}


RUNNERS = {"sql": _sql, "pipeline": _pipeline, "api_replay": _api_replay,
           "advice": lambda fix: {"ok": True, "note": "acknowledged; owned by another team"}}


def execute(fix: dict) -> dict:
    try:
        return RUNNERS[fix["kind"]](fix)
    except Exception as exc:  # noqa: BLE001 - the failure is stored on the fix
        return {"ok": False, "error": str(exc)}
