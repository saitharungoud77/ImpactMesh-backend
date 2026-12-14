"""Shared plumbing for the mock microservices: chaos switches and request logging.

Chaos switches live in app.services.chaos so the platform UI can flip them:
  latency_ms (int)   extra delay per request
  require_auth (bool) reject requests without "Authorization: Bearer demo"
  drop_field (str)    remove this field from JSON responses (breaks the OpenAPI contract)
"""
import asyncio
import json
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from app.core import db


def chaos(service: str) -> dict:
    row = db.fetch_one("SELECT chaos FROM app.services WHERE name = %s", (service,))
    return row["chaos"] if row else {}


def _log(service: str, req: Request, status: int, ms: int, body_in: bytes, body_out: bytes) -> None:
    def parse(raw: bytes):
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            return {"raw": raw.decode(errors="replace")[:500]}
    replay_of = req.headers.get("x-replay-of")
    db.execute("""INSERT INTO app.api_request_log
                  (service, method, path, status, latency_ms, request_body, response_body, replay_of)
                  VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
               (service, req.method, req.url.path, status, ms, db.json(parse(body_in)), db.json(parse(body_out)),
                int(replay_of) if replay_of else None))


def install(app: FastAPI, service: str) -> None:
    """Apply chaos and log every request (except docs) to app.api_request_log."""

    @app.middleware("http")
    async def observe(request: Request, call_next):
        if request.url.path in ("/openapi.json", "/docs", "/health"):
            return await call_next(request)
        started, body_in = time.perf_counter(), await request.body()
        cfg = await asyncio.to_thread(chaos, service)
        if cfg.get("latency_ms"):
            await asyncio.sleep(int(cfg["latency_ms"]) / 1000)
        if cfg.get("require_auth") and request.headers.get("authorization") != "Bearer demo":
            response: Response = JSONResponse({"detail": "missing or invalid token"}, status_code=401)
        else:
            response = await call_next(request)
        body_out = b"".join([chunk async for chunk in response.body_iterator])
        if cfg.get("drop_field") and response.status_code < 400:
            data = json.loads(body_out)
            data.pop(cfg["drop_field"], None)
            body_out = json.dumps(data).encode()
        ms = int((time.perf_counter() - started) * 1000)
        await asyncio.to_thread(_log, service, request, response.status_code, ms, body_in, body_out)
        return Response(body_out, status_code=response.status_code, media_type="application/json")

    @app.get("/health", include_in_schema=False)
    def health() -> dict:
        return {"ok": True, "service": service}
