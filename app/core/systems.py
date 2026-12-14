"""Which pipelines and APIs belong to which data source.

The demo database feeds payments-api/customers-api through etl_daily_orders. The carsales database (an added
source whose dbname is "carsales") feeds inventory-api through etl_vehicle_stock. Sources with no entry here
are checked by the Database agent only.
"""
from app.core import db, sources

SYSTEMS = {
    "demo": {"services": ["payments-api", "customers-api"], "jobs": ["etl_daily_orders"]},
    "carsales": {"services": ["inventory-api"], "jobs": ["etl_vehicle_stock"]},
}


def key_for(src: dict) -> str | None:
    if src.get("builtin"):
        return "demo"
    name = (src.get("dbname") or "").lower()
    return name if name in SYSTEMS else None


def services_for(src: dict) -> list[str]:
    key = key_for(src)
    return SYSTEMS[key]["services"] if key else []


def jobs_for(src: dict) -> list[str]:
    """Built-in jobs of the source's system, plus pipelines made for it on the Pipelines page."""
    from app.pipeline import defs  # late import: defs imports sources, keep this module light

    key = key_for(src)
    return (SYSTEMS[key]["jobs"] if key else []) + defs.names_for(src["id"])


def agents_for(src: dict) -> list[str]:
    """Detection agents that have something to check on this source."""
    return ["database"] + (["api"] if services_for(src) else []) + (["pipeline"] if jobs_for(src) else [])


def source_for(system: str) -> dict | None:
    """The connectable source behind a system: the demo DB, or the first added source with that dbname."""
    if system == "demo":
        return sources.builtin()
    row = db.fetch_one("SELECT id FROM app.data_sources WHERE lower(dbname) = %s ORDER BY id LIMIT 1", (system,))
    return sources.get(row["id"]) if row else None
