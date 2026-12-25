"""Render vapi/assistant.json from the prompt and tool specs, and optionally push it.

    python scripts/build_assistant.py --server-url https://your-host/vapi/webhook \
        --transfer-number +15551234567
    python scripts/build_assistant.py ... --push   # needs VAPI_API_KEY and VAPI_ASSISTANT_ID

Without --push nothing leaves your machine.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.tools import TOOL_SPECS, TRANSFER_SPEC  # noqa: E402

VAPI_API = "https://api.vapi.ai"


def build(server_url: str, transfer_number: str, secret_placeholder: bool = True) -> dict:
    prompt = (ROOT / "prompts" / "system.md").read_text(encoding="utf-8")
    function_tools = [
        {
            "type": "function",
            "function": {k: spec[k] for k in ("name", "description", "parameters")},
            "server": {"url": server_url},
            "messages": [{"type": "request-start", "content": "One moment while I check that."}]
            if spec["name"] == "lookup_order"
            else [],
        }
        for spec in TOOL_SPECS
    ]
    transfer_tool = {
        "type": "transferCall",
        "function": {"name": TRANSFER_SPEC["name"], "description": TRANSFER_SPEC["description"]},
        "destinations": [
            {
                "type": "number",
                "number": transfer_number,
                "message": "I'm connecting you to a teammate now and I've passed on the details.",
                "description": "support_team",
            }
        ],
    }
    server = {"url": server_url}
    if secret_placeholder:
        server["secret"] = "${VAPI_SERVER_SECRET}"
    return {
        "name": "Maple & Co. Support (Ava)",
        "firstMessage": "Thanks for calling Maple and Co. This is Ava. How can I help today?",
        "model": {
            "provider": "openai",
            "model": "gpt-4o",
            "temperature": 0.3,
            "messages": [{"role": "system", "content": prompt}],
            "tools": function_tools + [transfer_tool],
        },
        "voice": {"provider": "vapi", "voiceId": "Elliot"},
        "transcriber": {"provider": "deepgram", "model": "nova-3", "language": "en"},
        "silenceTimeoutSeconds": 20,
        "maxDurationSeconds": 600,
        "endCallPhrases": ["have a great day", "goodbye"],
        "server": server,
        "serverMessages": ["tool-calls", "end-of-call-report", "status-update"],
        "analysisPlan": {
            "summaryPlan": {"enabled": True},
            "successEvaluationPlan": {"enabled": True, "rubric": "PassFail"},
        },
    }


def push(config: dict, api_key: str, assistant_id: str, client: httpx.Client | None = None) -> dict:
    """PATCH the existing assistant. The server secret placeholder is filled from env first."""
    body = json.loads(json.dumps(config).replace("${VAPI_SERVER_SECRET}", os.getenv("VAPI_SERVER_SECRET", "")))
    if not body["server"].get("secret"):
        body["server"].pop("secret", None)
    c = client or httpx.Client(timeout=20)
    resp = c.patch(
        f"{VAPI_API}/assistant/{assistant_id}",
        headers={"Authorization": f"Bearer {api_key}"},
        json=body,
    )
    resp.raise_for_status()
    return resp.json()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--server-url", default="https://YOUR-HOST/vapi/webhook")
    ap.add_argument("--transfer-number", default="+15550100000")
    ap.add_argument("--out", default=str(ROOT / "vapi" / "assistant.json"))
    ap.add_argument("--push", action="store_true")
    args = ap.parse_args(argv)

    config = build(args.server_url, args.transfer_number)
    Path(args.out).write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    if args.push:
        key, aid = os.getenv("VAPI_API_KEY"), os.getenv("VAPI_ASSISTANT_ID")
        if not key or not aid:
            print("Set VAPI_API_KEY and VAPI_ASSISTANT_ID to push.", file=sys.stderr)
            return 2
        push(config, key, aid)
        print(f"updated assistant {aid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
