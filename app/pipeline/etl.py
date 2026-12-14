"""Demo ETL: vendor CSV -> staging.orders_raw -> crm.orders, with a run log.

Steps: extract, (drift guard), transform, load, quality_check. Like many real pipelines it loads first and
checks after, so a renamed column produces NULL keys in the target table and a FAILED run, unless the
drift guard is on, which pauses the run before the load.
"""
from decimal import Decimal

from app.core import db
from app.pipeline import guard, runlog
from app.pipeline.jobs import JOBS, schema_diff

JOB = JOBS["etl_daily_orders"]


def run() -> dict:
    """Run the job once and return the run record."""
    run_id, steps, mapping = runlog.start(JOB), [], runlog.aliases(JOB.name)
    status, error, rows_in, loaded, diff = "failed", None, 0, 0, None
    try:
        header, raw = runlog.read_csv(runlog.source_path(JOB))
        rows_in, diff = len(raw), schema_diff(JOB.expected, header, mapping)
        runlog.step(steps, "extract", "ok", f"{rows_in} rows, columns: {', '.join(header)}")
        guard.check(JOB.name, header, mapping, run_id)

        rows = [{mapping.get(k, k): v for k, v in r.items()} for r in raw]
        records = [(int(r["order_id"]), int(r["customer_id"]) if r.get("customer_id") else None, r.get("sku"),
                    int(r["quantity"]), Decimal(r["amount"]), r["order_date"]) for r in rows]
        runlog.step(steps, "transform", "ok", f"{len(records)} rows mapped (aliases: {mapping or 'none'})")

        with db.tx() as conn:
            conn.execute("DELETE FROM staging.orders_raw WHERE batch_id = %s", (run_id,))
            with conn.cursor() as cur:
                cur.executemany("INSERT INTO staging.orders_raw (batch_id, payload) VALUES (%s, %s)",
                                [(run_id, db.json(r)) for r in raw])
                cur.executemany("""INSERT INTO crm.orders (order_id, customer_id, sku, quantity, amount, order_date, batch_id)
                                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                                   ON CONFLICT (order_id) DO UPDATE SET customer_id = EXCLUDED.customer_id,
                                     sku = EXCLUDED.sku, quantity = EXCLUDED.quantity, amount = EXCLUDED.amount,
                                     order_date = EXCLUDED.order_date, batch_id = EXCLUDED.batch_id""",
                                [(*r, run_id) for r in records])
        loaded = len(records)
        runlog.step(steps, "load", "ok", f"{loaded} rows upserted into {JOB.target}")

        nulls = db.fetch_one("SELECT count(*) AS n FROM crm.orders WHERE batch_id = %s AND customer_id IS NULL",
                             (run_id,))["n"]
        if diff["missing"] or nulls:
            raise ValueError(f"quality_check failed: {nulls} rows with NULL customer_id; "
                             f"contract columns missing from file: {diff['missing'] or 'none'}; "
                             f"unexpected columns: {diff['unexpected'] or 'none'}")
        runlog.step(steps, "quality_check", "ok", "contract satisfied, no NULL keys")
        guard.save_baseline(JOB.name, [mapping.get(c, c) for c in header])
        status = "success"
    except guard.Paused as exc:
        status, error = "blocked", str(exc)
        runlog.step(steps, "drift_guard", "failed", error)
    except Exception as exc:  # noqa: BLE001 - every failure is recorded on the run
        error = str(exc)
        runlog.fail_step(steps, error)
    return runlog.finish(run_id, status, rows_in, loaded, error, steps, diff)
