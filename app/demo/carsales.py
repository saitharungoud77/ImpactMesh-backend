"""Car-sales scenario: the same kind of incident as the demo, on the carsales database.

reset(): loads a good stock file (baseline), then a file where the dealer group renamed on_road_price_inr to
price_inr (NULL prices, FAILED run), then sends price-quote traffic to inventory-api (502 for those cars).
vendor_change(): delivers another renamed file, to show what the drift guard does with it.
"""
import csv
from datetime import date

import httpx

from app.core import db
from app.pipeline import guard, runlog, stock_etl
from app.pipeline.jobs import JOBS
from app.services import registry

JOB = JOBS["etl_vehicle_stock"]
RENAMED = {"on_road_price_inr": "price_inr"}


def _vehicles(offset: int, limit: int) -> list[tuple]:
    with stock_etl.connect() as conn:
        return conn.execute("""SELECT vin, dealership_id, model_id, msrp_inr FROM public.vehicles
                               WHERE status = 'In Stock' ORDER BY vehicle_id OFFSET %s LIMIT %s""",
                            (offset, limit)).fetchall()


def _write(rows: list[tuple], renamed: bool) -> None:
    header = [RENAMED.get(c, c) if renamed else c for c in JOB.expected]
    path = runlog.source_path(JOB)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        out = csv.writer(fh)
        out.writerow(header)
        for vin, dealer, model, msrp in rows:
            out.writerow([vin.strip(), dealer, model, int(msrp * 1.12), date.today().isoformat()])


def send_traffic(vins: list[str]) -> dict:
    base = next((s["base_url"] for s in registry.list_services() if s["name"] == "inventory-api"), None)
    statuses: dict[int, int] = {}
    try:
        with httpx.Client(base_url=base or "http://localhost:8103", timeout=10) as client:
            for vin in vins:
                code = client.post("/v1/quotes", json={"vin": vin.strip()}).status_code
                statuses[code] = statuses.get(code, 0) + 1
    except httpx.ConnectError:
        return {"requests": 0, "statuses": {}, "note": "inventory-api is not running on port 8103"}
    return {"requests": len(vins), "statuses": statuses}


def reset() -> dict:
    stock_etl.ensure_table()
    with stock_etl.connect() as conn:
        conn.execute("DELETE FROM public.vehicle_stock")
    with db.tx() as conn:
        conn.execute("DELETE FROM app.etl_runs WHERE job = %s", (JOB.name,))
        conn.execute("DELETE FROM app.api_request_log WHERE service = 'inventory-api'")
        conn.execute("DELETE FROM app.pipeline_config WHERE job = %s", (JOB.name,))
        conn.execute("DELETE FROM app.schema_baselines WHERE scope = 'job' AND object = %s", (JOB.name,))
        conn.execute("DELETE FROM app.drift_events WHERE object = %s", (JOB.name,))
    good, bad = _vehicles(0, 80), _vehicles(80, 60)
    if not good or not bad:
        raise ValueError("carsales has too few vehicles 'In Stock' for the scenario")
    _write(good, renamed=False)
    first = stock_etl.run()
    _write(bad, renamed=True)
    second = stock_etl.run()
    traffic = send_traffic([v[0] for v in bad] + [v[0] for v in good[:20]])
    return {"first_run": first["status"], "second_run": second["status"], **traffic}


def vendor_change() -> dict:
    """Another day, another renamed file. With the guard on it is paused; with it off it damages more rows."""
    rows = _vehicles(140, 40) or _vehicles(0, 40)
    _write(rows, renamed=True)
    run = stock_etl.run()
    traffic = send_traffic([v[0] for v in rows]) if run["status"] != "blocked" else {"requests": 0, "statuses": {}}
    return {"run": run["status"], "error": run["error"], "guard": guard.enabled(JOB.name), **traffic}
