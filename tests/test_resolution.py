from app.agents.resolution_agent import propose


def f(id_, agent, category, source, column=None, **meta):
    return {"id": id_, "agent": agent, "category": category, "source": source, "column": column,
            "issue": "x → 502", "affected": 3, "severity": "High", "sample": [], "meta": meta}


def test_linked_chain_gets_pipeline_fix_first_then_replay():
    drift = f("etl:j:schema_drift", "pipeline", "schema_drift", "j", run_id=1, missing=["customer_id"],
              unexpected=["customer_ref"], target="crm.orders")
    null = f("db:orders:customer_id:null", "database", "null", "orders", "customer_id", type="integer", pk="order_id")
    api = f("api:p:failure", "api", "failure", "payments-api", log_ids=[1, 2, 3], keys=[1, 2, 3])
    fixes = propose([drift, null, api], linked={drift["id"], null["id"], api["id"]})
    assert [x["kind"] for x in fixes] == ["pipeline", "api_replay", "sql"]
    assert fixes[0]["params"]["aliases"] == {"customer_ref": "customer_id"}


def test_unlinked_text_null_gets_default_and_nothing_executes():
    null = f("db:employees:department:null", "database", "null", "employees", "department", type="text", pk="id")
    (fix,) = propose([null], linked=set())
    assert fix["kind"] == "sql" and "Unassigned" in fix["code"] and fix["rollback"]
