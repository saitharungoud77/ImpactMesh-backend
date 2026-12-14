"""customers-api: read-only customer lookup over crm.customers. Port 8102."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.core import db
from mock_services.common.observability import install

app = FastAPI(title="customers-api", version="1.0.0")
install(app, "customers-api")


class Customer(BaseModel):
    id: int
    full_name: str
    email: str | None
    status: str


@app.get("/customers/{customer_id}", response_model=Customer)
def get_customer(customer_id: int) -> Customer:
    row = db.fetch_one("SELECT id, full_name, email FROM crm.customers WHERE id = %s", (customer_id,))
    if not row:
        raise HTTPException(404, f"customer {customer_id} not found")
    return Customer(**row, status="active")
