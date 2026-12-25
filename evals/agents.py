"""Ways to produce a transcript for a scripted call.

- OpenAIChatAgent: runs the real prompt and tool specs against an OpenAI
  chat model (the same model family assistant.json uses), executing tools
  with the same code the webhook uses. This tests the brain of the agent:
  prompt, tool choice and wording. It does not test voice, speech-to-text
  or Twilio audio.
- ReplayAgent: scores transcripts you already have, e.g. hand-written
  samples or calls exported from Vapi, without any API key.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx

from app.tools import TOOL_SPECS, TRANSFER_SPEC, run_tool

ROOT = Path(__file__).resolve().parents[1]
FIRST_MESSAGE = "Thanks for calling Maple and Co. This is Ava. How can I help today?"


def _execute(name: str, args: dict[str, Any]) -> str:
    if name == "transferCall":
        return "Transferring the caller to the support team now."
    return run_tool(name, args)


class OpenAIChatAgent:
    max_tool_rounds = 4

    def __init__(self, api_key: str | None = None, model: str | None = None, base_url: str | None = None,
                 client: httpx.Client | None = None, system_prompt: str | None = None) -> None:
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model or os.getenv("EVAL_MODEL", "gpt-4o")
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.client = client or httpx.Client(timeout=60)
        self.system_prompt = system_prompt or (ROOT / "prompts" / "system.md").read_text(encoding="utf-8")
        self.tools = [{"type": "function", "function": spec} for spec in TOOL_SPECS + [TRANSFER_SPEC]]

    def _complete(self, messages: list[dict[str, Any]]) -> dict[str, Any]:
        resp = self.client.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "messages": messages, "tools": self.tools, "temperature": 0.3},
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]

    def run(self, scenario: dict[str, Any]) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "assistant", "content": FIRST_MESSAGE},
        ]
        transcript: list[dict[str, Any]] = [{"role": "assistant", "text": FIRST_MESSAGE}]
        for line in scenario["caller"]:
            messages.append({"role": "user", "content": line})
            transcript.append({"role": "user", "text": line})
            transferred = False
            for _ in range(self.max_tool_rounds + 1):
                msg = self._complete(messages)
                calls = msg.get("tool_calls") or []
                text = msg.get("content") or ""
                messages.append({"role": "assistant", "content": text or None, **({"tool_calls": calls} if calls else {})})
                if text:
                    transcript.append({"role": "assistant", "text": text})
                if not calls:
                    break
                for call in calls:
                    name = call["function"]["name"]
                    try:
                        args = json.loads(call["function"].get("arguments") or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    result = _execute(name, args)
                    transferred = transferred or name == "transferCall"
                    transcript.append({"role": "tool", "name": name, "args": args, "result": result})
                    messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
                if transferred:
                    break
            if transferred:
                break  # the call has left the agent
        return transcript


class ReplayAgent:
    """Reads {"scenario_id": [events...]} and fills in tool results by running the tools."""

    def __init__(self, path: Path) -> None:
        self.transcripts = json.loads(Path(path).read_text(encoding="utf-8"))

    def run(self, scenario: dict[str, Any]) -> list[dict[str, Any]]:
        events = self.transcripts.get(scenario["id"])
        if events is None:
            raise KeyError(f"no recorded transcript for {scenario['id']}")
        out = []
        for e in events:
            if e["role"] == "tool" and "result" not in e:
                e = {**e, "result": _execute(e["name"], e.get("args") or {})}
            out.append(e)
        return out
