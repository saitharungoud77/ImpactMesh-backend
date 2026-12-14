"""Registered APIs (the mock microservices by default) and their chaos switches."""
import httpx

from app.core import db
from app.core.config import get_settings


def seed_defaults() -> None:
    s = get_settings()
    for name, url in (("payments-api", s.payments_api_url), ("customers-api", s.customers_api_url),
                      ("inventory-api", s.inventory_api_url)):
        db.execute("INSERT INTO app.services (name, base_url) VALUES (%s, %s) "
                   "ON CONFLICT (name) DO UPDATE SET base_url = EXCLUDED.base_url", (name, url))


def list_services() -> list[dict]:
    services = db.fetch_all("SELECT * FROM app.services ORDER BY name")
    for svc in services:
        try:
            svc["healthy"] = httpx.get(f"{svc['base_url']}/health", timeout=2).status_code == 200
        except httpx.HTTPError:
            svc["healthy"] = False
    return services


def register(name: str, base_url: str) -> None:
    db.execute("INSERT INTO app.services (name, base_url) VALUES (%s, %s) "
               "ON CONFLICT (name) DO UPDATE SET base_url = EXCLUDED.base_url", (name, base_url.rstrip("/")))


def set_chaos(name: str, chaos: dict) -> None:
    db.execute("UPDATE app.services SET chaos = %s WHERE name = %s", (db.json(chaos), name))


def openapi(base_url: str) -> dict | None:
    try:
        r = httpx.get(f"{base_url}/openapi.json", timeout=3)
        return r.json() if r.status_code == 200 else None
    except httpx.HTTPError:
        return None
