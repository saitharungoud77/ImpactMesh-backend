"""Car-sales ETL: the dealer group's daily stock file -> carsales public.vehicle_stock, with a run log.

Same shape as the demo job: extract, (drift guard), transform, load (upsert on vin), quality_check. It loads
first and checks after, so a renamed price column leaves NULL prices and a FAILED run, unless the drift
guard is on. It writes with the carsales source's own credentials: it plays the client's pipeline, not an agent.
"""
import psycopg

from app.core import systems
from app.pipeline import guard, runlog
from app.pipeline.jobs import JOBS, schema_diff

JOB = JOBS["etl_vehicle_stock"]
SETUP_HINT = ("Run backend/sql/carsales/stock_pipeline_setup.sql once on the carsales database in pgAdmin "
              "(as postgres), then try again.")

DDL = """CREATE TABLE IF NOT EXISTS public.vehicle_stock (
  vin char(17) PRIMARY KEY, dealership_id int NOT NULL, model_id int NOT NULL,
  on_road_price_inr int, stock_date date NOT NULL, batch_id int NOT NULL)"""

UPSERT = """INSERT INTO public.vehicle_stock (vin, dealership_id, model_id, on_road_price_inr, stock_date, batch_id)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (vin) DO UPDATE SET dealership_id = EXCLUDED.dealership_id, model_id = EXCLUDED.model_id,
              on_road_price_inr = EXCLUDED.on_road_price_inr, stock_date = EXCLUDED.stock_date,
              batch_id = EXCLUDED.batch_id"""


def connect() -> psycopg.Connection:
    src = systems.source_for("carsales")
    if not src:
        raise LookupError("no carsales data source: add the carsales database on the Connect page first")
    return psycopg.connect(src["dsn"])


def ensure_table() -> None:
    try:
        with connect() as conn:
            conn.execute(DDL)
    except psycopg.errors.InsufficientPrivilege as exc:
        raise PermissionError(f"cannot create public.vehicle_stock: {exc}. {SETUP_HINT}") from exc


def run() -> dict:
    run_id, steps, mapping = runlog.start(JOB), [], runlog.aliases(JOB.name)
    status, error, rows_in, loaded, diff = "failed", None, 0, 0, None
    try:
        header, raw = runlog.read_csv(runlog.source_path(JOB))
        rows_in, diff = len(raw), schema_diff(JOB.expected, header, mapping)
        runlog.step(steps, "extract", "ok", f"{rows_in} rows, columns: {', '.join(header)}")
        guard.check(JOB.name, header, mapping, run_id)

        rows = [{mapping.get(k, k): v for k, v in r.items()} for r in raw]
        records = [(r["vin"], int(r["dealership_id"]), int(r["model_id"]),
                    int(r["on_road_price_inr"]) if r.get("on_road_price_inr") else None, r["stock_date"], run_id)
                   for r in rows]
        runlog.step(steps, "transform", "ok", f"{len(records)} rows mapped (aliases: {mapping or 'none'})")

        with connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(UPSERT, records)
            nulls = conn.execute("SELECT count(*) FROM public.vehicle_stock WHERE batch_id = %s "
                                 "AND on_road_price_inr IS NULL", (run_id,)).fetchone()[0]
        loaded = len(records)
        runlog.step(steps, "load", "ok", f"{loaded} rows upserted into {JOB.target}")
        if diff["missing"] or nulls:
            raise ValueError(f"quality_check failed: {nulls} rows with NULL on_road_price_inr; "
                             f"contract columns missing from file: {diff['missing'] or 'none'}; "
                             f"unexpected columns: {diff['unexpected'] or 'none'}")
        runlog.step(steps, "quality_check", "ok", "contract satisfied, every vehicle has a price")
        guard.save_baseline(JOB.name, [mapping.get(c, c) for c in header])
        status = "success"
    except guard.Paused as exc:
        status, error = "blocked", str(exc)
        runlog.step(steps, "drift_guard", "failed", error)
    except psycopg.errors.InsufficientPrivilege as exc:
        error = f"{exc}. {SETUP_HINT}"
        runlog.fail_step(steps, error)
    except Exception as exc:  # noqa: BLE001 - every failure is recorded on the run
        error = str(exc)
        runlog.fail_step(steps, error)
    return runlog.finish(run_id, status, rows_in, loaded, error, steps, diff)
