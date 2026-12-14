"""The data contracts of every ETL job ImpactMesh watches, and which system (data source) each belongs to.

"demo" is the built-in CRM database; "carsales" is the added database whose dbname is carsales.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Job:
    name: str
    system: str               # "demo" | "carsales" (see app.core.systems)
    source_file: str          # vendor file in settings.vendor_dir
    target: str               # schema.table it loads into
    key: str                  # business key: upsert key and what API requests carry
    expected: list[str] = field(default_factory=list)
    required: list[str] = field(default_factory=list)  # must not be NULL after load

    @property
    def table(self) -> str:
        return self.target.split(".")[-1]

    @property
    def schema(self) -> str:
        return self.target.split(".")[0]


JOBS = {
    "etl_daily_orders": Job("etl_daily_orders", "demo", "orders_daily.csv", "crm.orders", "order_id",
                            ["order_id", "customer_id", "sku", "quantity", "amount", "order_date"],
                            ["order_id", "customer_id", "amount"]),
    "etl_vehicle_stock": Job("etl_vehicle_stock", "carsales", "vehicle_stock_daily.csv", "public.vehicle_stock", "vin",
                             ["vin", "dealership_id", "model_id", "on_road_price_inr", "stock_date"],
                             ["vin", "on_road_price_inr"]),
}


def schema_diff(expected: list[str], found: list[str], aliases: dict[str, str]) -> dict:
    """Compare a file header (after aliases) with the expected columns."""
    mapped = [aliases.get(c, c) for c in found]
    return {"missing": [c for c in expected if c not in mapped],
            "unexpected": [c for c in found if aliases.get(c, c) not in expected], "aliases": aliases}
