"""Vapi server URL endpoint.

Vapi POSTs every server message to one URL as {"message": {...}}. We handle:
- tool-calls: run the tool and answer {"results": [{"toolCallId", "result"}]}
- end-of-call-report: log the call (JSONL, optional Make.com)
- anything else (status-update, transcript, ...): 200 with an empty body
"""

from __future__ import annotations

import hmac
import json
import logging
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request

from app import calllog, tools
from app.config import Settings

log = logging.getLogger(__name__)


def _parse_arguments(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _tool_calls(message: dict[str, Any]) -> list[dict[str, Any]]:
    calls = message.get("toolCallList")
    if calls is None:  # older payload shape
        calls = [t.get("toolCall", {}) for t in message.get("toolWithToolCallList") or []]
    return calls or []


def handle_tool_calls(message: dict[str, Any]) -> dict[str, Any]:
    results = []
    for call in _tool_calls(message):
        fn = call.get("function") or {}
        name = fn.get("name") or call.get("name") or ""
        args = _parse_arguments(fn.get("arguments", call.get("arguments")))
        result = tools.run_tool(name, args)
        results.append({"toolCallId": call.get("id", ""), "result": result})
    return {"results": results}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="Vapi support agent webhook")

    def check_secret(x_vapi_secret: str | None, authorization: str | None) -> None:
        if not settings.vapi_secret:
            return
        supplied = x_vapi_secret or ""
        if not supplied and authorization and authorization.lower().startswith("bearer "):
            supplied = authorization[7:]
        if not hmac.compare_digest(supplied, settings.vapi_secret):
            raise HTTPException(status_code=401, detail="bad secret")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/vapi/webhook")
    async def webhook(
        request: Request,
        x_vapi_secret: str | None = Header(default=None),
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        check_secret(x_vapi_secret, authorization)
        try:
            body = await request.json()
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="invalid JSON")
        message = (body or {}).get("message") or {}
        kind = message.get("type")
        if kind == "tool-calls":
            return handle_tool_calls(message)
        if kind == "end-of-call-report":
            record = calllog.flatten_report(message)
            calllog.append_record(record, settings.call_log_path)
            calllog.forward_to_make(record, settings.make_webhook_url)
            return {}
        return {}

    return app


app = create_app()
