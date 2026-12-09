"""HTTP API: form and email webhooks in, decisions out.

Run it with: uv run uvicorn leadqual.app:app
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import sys
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from .config import build_pipeline
from .ingest import ingest_email, ingest_form
from .models import Decision, Lead
from .pipeline import Pipeline

MAX_BODY_BYTES = 64 * 1024  # a real enquiry is a few KB; anything bigger is rejected


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Only ids and outcomes: never names, emails or messages."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {"ts": self.formatTime(record), "level": record.levelname, "event": record.getMessage()}
        entry.update(getattr(record, "fields", {}))
        return json.dumps(entry)


log = logging.getLogger("leadqual")
if not log.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    log.addHandler(handler)
    log.setLevel(logging.INFO)


def check_secret(request: Request) -> None:
    expected = os.environ.get("WEBHOOK_SECRET")
    if not expected:  # refuse to run open to the internet by mistake
        raise HTTPException(503, "WEBHOOK_SECRET is not configured")
    given = request.headers.get("x-webhook-secret", "")
    if not hmac.compare_digest(given.encode(), expected.encode()):  # constant-time compare
        raise HTTPException(401, "invalid secret")


async def read_body(request: Request) -> bytes:
    """Read the body but stop as soon as it passes the limit, even without Content-Length."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        raise HTTPException(413, "body too large")
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(413, "body too large")
    return body


def create_app(pipeline: Pipeline | None = None) -> FastAPI:
    app = FastAPI(title="Lead qualification agent")
    state: dict[str, Pipeline] = {}

    def get_pipeline() -> Pipeline:
        if "p" not in state:  # built on first use, so importing the app needs no credentials
            state["p"] = pipeline or build_pipeline()
        return state["p"]

    async def handle(lead: Lead) -> dict[str, Any]:
        log.info("lead_received", extra={"fields": {"lead_id": lead.lead_id, "channel": lead.channel}})
        # The model call blocks for seconds: run it in a worker thread, not the event loop.
        decision: Decision = await run_in_threadpool(get_pipeline().process, lead)
        log.info("lead_decided", extra={"fields": {
            "lead_id": decision.lead_id, "tier": decision.tier, "route": decision.route,
            "latency_ms": decision.latency_ms, "error": bool(decision.error)}})
        return decision.model_dump(mode="json")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/leads/form")
    async def form_lead(request: Request) -> dict[str, Any]:
        check_secret(request)
        try:
            payload = json.loads(await read_body(request))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise HTTPException(400, "body must be JSON") from None
        if not isinstance(payload, dict):
            raise HTTPException(400, "body must be a JSON object")
        return await handle(ingest_form(payload))

    @app.post("/leads/email")
    async def email_lead(request: Request) -> dict[str, Any]:
        check_secret(request)
        raw = await read_body(request)  # bytes: the email parser handles the charset
        if not raw.strip():
            raise HTTPException(400, "empty email")
        return await handle(ingest_email(raw))

    return app


app = create_app()
