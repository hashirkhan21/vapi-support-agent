"""Turn Vapi end-of-call reports into one flat record per call.

Records go to a JSONL file (read by scripts/review_calls.py) and, if
MAKE_WEBHOOK_URL is set, to a Make.com scenario (e.g. a Google Sheets row).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import httpx

log = logging.getLogger(__name__)

TRANSFER_REASONS = {"assistant-forwarded-call", "call.in-progress.twilio-completed-call-transfer"}


def _messages(report: dict[str, Any]) -> list[dict[str, Any]]:
    artifact = report.get("artifact") or {}
    msgs = artifact.get("messages") or report.get("messages") or []
    out = []
    for m in msgs:
        role = m.get("role")
        text = m.get("message") or m.get("content") or ""
        if role in ("bot", "assistant") and text:
            out.append({"role": "assistant", "text": text})
        elif role == "user" and text:
            out.append({"role": "user", "text": text})
        elif role in ("tool_calls", "tool_call_result"):
            out.append({"role": role, "raw": m})
    return out


def _tools_used(report: dict[str, Any]) -> list[str]:
    names = []
    for m in (report.get("artifact") or {}).get("messages") or []:
        for tc in m.get("toolCalls") or []:
            name = (tc.get("function") or {}).get("name")
            if name:
                names.append(name)
    return names


def flatten_report(report: dict[str, Any]) -> dict[str, Any]:
    call = report.get("call") or {}
    analysis = report.get("analysis") or {}
    ended = report.get("endedReason") or ""
    tools = _tools_used(report)
    return {
        "call_id": call.get("id", ""),
        "started_at": report.get("startedAt") or call.get("createdAt", ""),
        "duration_seconds": report.get("durationSeconds"),
        "ended_reason": ended,
        "transferred": ended in TRANSFER_REASONS or "transferCall" in tools,
        "tools_used": tools,
        "summary": analysis.get("summary") or report.get("summary") or "",
        "success": analysis.get("successEvaluation"),
        "messages": _messages(report),
    }


def append_record(record: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def forward_to_make(record: dict[str, Any], url: str, client: httpx.Client | None = None) -> bool:
    """Send a slim record to Make. Never raises: logging must not break the webhook."""
    if not url:
        return False
    slim = {k: v for k, v in record.items() if k != "messages"}
    slim["tools_used"] = ", ".join(record.get("tools_used") or [])
    try:
        c = client or httpx.Client(timeout=5)
        resp = c.post(url, json=slim)
        resp.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        log.warning("Make webhook failed: %s", exc)
        return False
