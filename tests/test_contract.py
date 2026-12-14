from app.pipeline.jobs import JOBS, schema_diff

EXPECTED = JOBS["etl_daily_orders"].expected


def test_renamed_column_is_reported_as_drift():
    diff = schema_diff(EXPECTED, ["order_id", "customer_ref", "sku", "quantity", "amount", "order_date"], {})
    assert diff["missing"] == ["customer_id"]
    assert diff["unexpected"] == ["customer_ref"]


def test_alias_resolves_drift():
    diff = schema_diff(EXPECTED, ["order_id", "customer_ref", "sku", "quantity", "amount", "order_date"],
                       {"customer_ref": "customer_id"})
    assert diff["missing"] == [] and diff["unexpected"] == []
