"""Run any ETL job by name (used by the API, fixes and scenarios)."""
from app.pipeline import etl, runlog, stock_etl

RUNNERS = {"etl_daily_orders": etl.run, "etl_vehicle_stock": stock_etl.run}


def run(job: str) -> dict:
    if job not in RUNNERS:
        raise LookupError(f"unknown job {job}")
    return RUNNERS[job]()


def add_aliases(job: str, mapping: dict[str, str]) -> None:
    runlog.set_aliases(job, {**runlog.aliases(job), **mapping})
