"""Demo scenario: reset the client DB, run the ETL on the drifted vendor file
(fails, leaves NULL customer_id), then send payment traffic (502s)."""
import httpx

from app.core import db
from app.core.config import BACKEND_DIR
from app.pipeline import etl
from app.services import registry


def reset() -> dict:
    with db.tx() as conn:
        conn.execute((BACKEND_DIR / "sql" / "demo_seed.sql").read_text())
        # only this scenario's own records: the car-sales scenario keeps its runs, logs and baselines
        conn.execute("DELETE FROM app.etl_runs WHERE job = 'etl_daily_orders'")
        conn.execute("DELETE FROM app.api_request_log WHERE service IN ('payments-api', 'customers-api')")
        conn.execute("DELETE FROM app.pipeline_config WHERE job = 'etl_daily_orders'")
        conn.execute("DELETE FROM app.schema_baselines WHERE scope = 'job' AND object = 'etl_daily_orders'")
        conn.execute("DELETE FROM app.drift_events WHERE object = 'etl_daily_orders'")
        conn.execute("UPDATE app.services SET chaos = '{}'")
    run = etl.run()
    return {"etl_run": run["status"], **send_traffic()}


def send_traffic() -> dict:
    """One payment call per order in the latest batch, plus a few healthy older orders."""
    orders = db.fetch_all("""(SELECT order_id FROM crm.orders WHERE batch_id = (SELECT max(batch_id) FROM crm.orders))
                             UNION ALL (SELECT order_id FROM crm.orders WHERE batch_id = 0 ORDER BY order_id DESC LIMIT 40)""")
    base = next(s["base_url"] for s in registry.list_services() if s["name"] == "payments-api")
    statuses: dict[int, int] = {}
    try:
        with httpx.Client(base_url=base, timeout=10) as client:
            for o in orders:
                code = client.post("/v1/payments", json={"order_id": o["order_id"]}).status_code
                statuses[code] = statuses.get(code, 0) + 1
    except httpx.ConnectError:
        raise ConnectionError(f"payments-api is not running ({base}): start the mock APIs in terminal 2, "
                              "then press Reset demo scenario again") from None
    return {"requests": len(orders), "statuses": statuses}
