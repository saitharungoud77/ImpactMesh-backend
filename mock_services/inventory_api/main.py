"""inventory-api: on-road price quotes for cars in dealer stock. Port 8103.

Reads carsales public.vehicle_stock (loaded by etl_vehicle_stock). A vehicle whose on_road_price_inr is
NULL cannot be priced -> 502, which is how a renamed column in the stock file reaches the sales floor.
"""
import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.core import systems
from mock_services.common.observability import install

app = FastAPI(title="inventory-api", version="1.0.0")
install(app, "inventory-api")


class QuoteRequest(BaseModel):
    vin: str


class Quote(BaseModel):
    quote_id: str
    vin: str
    model_id: int
    dealership_id: int
    on_road_price_inr: int
    emi_60m_inr: int
    status: str


@app.post("/v1/quotes", response_model=Quote)
def create_quote(req: QuoteRequest) -> Quote:
    src = systems.source_for("carsales")
    if not src:
        raise HTTPException(503, "carsales database is not connected")
    with psycopg.connect(src["dsn"]) as conn:
        row = conn.execute("SELECT vin, model_id, dealership_id, on_road_price_inr FROM public.vehicle_stock "
                           "WHERE vin = %s", (req.vin,)).fetchone()
    if not row:
        raise HTTPException(404, f"vehicle {req.vin} is not in stock")
    vin, model_id, dealership_id, price = row
    if price is None:
        raise HTTPException(502, f"pricing lookup failed for {req.vin}: on_road_price_inr is NULL")
    emi = round(price * 0.8 * (0.0075 * 1.0075 ** 60) / (1.0075 ** 60 - 1))  # 80% loan, 9% p.a., 60 months
    return Quote(quote_id=f"Q-{vin.strip()}", vin=vin.strip(), model_id=model_id, dealership_id=dealership_id,
                 on_road_price_inr=price, emi_60m_inr=emi, status="quoted")
