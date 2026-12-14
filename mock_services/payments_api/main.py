"""payments-api: authorizes a payment for an order. Port 8101.

Looks up the order in crm.orders, then the customer through customers-api.
An order without a valid customer_id makes the upstream lookup fail -> 502.
"""
import os

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.core import db
from mock_services.common.observability import install

CUSTOMERS_API = os.getenv("CUSTOMERS_API_URL", "http://localhost:8102")

app = FastAPI(title="payments-api", version="1.0.0")
install(app, "payments-api")


class PaymentRequest(BaseModel):
    order_id: int


class Payment(BaseModel):
    payment_id: str
    order_id: int
    customer_id: int
    amount: float
    currency: str
    status: str


@app.post("/v1/payments", response_model=Payment)
def create_payment(req: PaymentRequest) -> Payment:
    order = db.fetch_one("SELECT order_id, customer_id, amount FROM crm.orders WHERE order_id = %s", (req.order_id,))
    if not order:
        raise HTTPException(404, f"order {req.order_id} not found")
    if order["customer_id"] is None:
        raise HTTPException(502, f"customer lookup failed for order {req.order_id}: customer_id is NULL")
    r = httpx.get(f"{CUSTOMERS_API}/customers/{order['customer_id']}", timeout=5)
    if r.status_code != 200:
        raise HTTPException(502, f"customer lookup failed for order {req.order_id}: upstream {r.status_code}")
    return Payment(payment_id=f"PAY-{req.order_id}", order_id=req.order_id, customer_id=order["customer_id"],
                   amount=float(order["amount"]), currency="EUR", status="authorized")
