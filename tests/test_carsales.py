from app.agents.rca_agent import _keys_sql
from app.agents.resolution_agent import propose
from app.pipeline.jobs import JOBS, schema_diff


def f(id_, agent, category, source, column=None, **meta):
    return {"id": id_, "agent": agent, "category": category, "source": source, "column": column,
            "issue": "POST /v1/quotes → 502", "affected": 3, "severity": "High", "sample": [], "meta": meta}


def test_renamed_price_column_is_drift_for_the_stock_job():
    job = JOBS["etl_vehicle_stock"]
    diff = schema_diff(job.expected, ["vin", "dealership_id", "model_id", "price_inr", "stock_date"], {})
    assert diff["missing"] == ["on_road_price_inr"] and diff["unexpected"] == ["price_inr"]


def test_stock_chain_gets_pipeline_fix_for_its_own_job_and_not_null_only():
    drift = f("etl:etl_vehicle_stock:schema_drift", "pipeline", "schema_drift", "etl_vehicle_stock", run_id=7,
              missing=["on_road_price_inr"], unexpected=["price_inr"], target="public.vehicle_stock",
              job="etl_vehicle_stock", key="vin", system="carsales")
    null = f("db:vehicle_stock:on_road_price_inr:null", "database", "null", "vehicle_stock", "on_road_price_inr",
             type="integer", pk="vin", schema="public")
    api = f("api:inventory-api:failure", "api", "failure", "inventory-api", log_ids=[1, 2], keys=["VIN1", "VIN2"])
    fixes = propose([drift, null, api], linked={drift["id"], null["id"], api["id"]})
    assert [x["kind"] for x in fixes] == ["pipeline", "api_replay", "sql"]
    assert fixes[0]["params"] == {"aliases": {"price_inr": "on_road_price_inr"}, "job": "etl_vehicle_stock"}
    assert "FOREIGN KEY" not in fixes[2]["code"] and "SET NOT NULL" in fixes[2]["code"]


def test_keys_sql_quotes_vins_and_drops_unsafe_values():
    assert _keys_sql([1, "MA1ABC123", "x'; DROP TABLE t; --"]) == "1,'MA1ABC123'"


def test_schema_drift_finding_carries_its_job_in_meta():
    from app.agents.pipeline_agent import _finding
    f = _finding("etl_vehicle_stock", "schema_drift", "drift", "High", 1, [], job="etl_vehicle_stock", run_id=3)
    assert f["source"] == "etl_vehicle_stock" and f["meta"]["job"] == "etl_vehicle_stock"
