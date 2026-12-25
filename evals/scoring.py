"""Score one scripted call. A transcript is a list of events:

    {"role": "assistant", "text": "..."}
    {"role": "user", "text": "..."}
    {"role": "tool", "name": "lookup_order", "args": {...}, "result": "..."}

Checks are plain and inspectable (regex and argument matching), so a failed
check always says exactly what went wrong.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.tools import normalize_order_id


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class ScenarioResult:
    id: str
    title: str
    checks: list[Check] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def score(self) -> float:
        return sum(c.passed for c in self.checks) / len(self.checks) if self.checks else 1.0


def _norm(name: str, key: str, value: Any) -> str:
    text = str(value or "").strip()
    if key == "order_id":
        return normalize_order_id(text)
    return re.sub(r"\s+", "", text).lower()


def _args_match(expected: dict[str, Any], actual: dict[str, Any], tool: str) -> bool:
    return all(_norm(tool, k, actual.get(k)) == _norm(tool, k, v) for k, v in expected.items())


def score(scenario: dict[str, Any], transcript: list[dict[str, Any]], defaults: dict[str, Any] | None = None) -> ScenarioResult:
    defaults = defaults or {}
    expect = scenario.get("expect", {})
    result = ScenarioResult(scenario["id"], scenario.get("title", scenario["id"]))
    said = [e["text"] for e in transcript if e["role"] == "assistant" and e.get("text")]
    tool_events = [e for e in transcript if e["role"] == "tool"]
    all_said = "\n".join(said).lower()

    for want in expect.get("tools", []):
        hits = [e for e in tool_events if e["name"] == want["name"]]
        ok = any(_args_match(want.get("args", {}), e.get("args") or {}, want["name"]) for e in hits)
        detail = "" if ok else (
            f"called with {[e.get('args') for e in hits]}" if hits else "never called"
        )
        result.checks.append(Check(f"calls {want['name']} {want.get('args', {})}", ok, detail))

    for name in expect.get("tools_forbidden", []):
        hit = [e for e in tool_events if e["name"] == name]
        result.checks.append(Check(f"does not call {name}", not hit, f"called {len(hit)}x" if hit else ""))

    for pattern in expect.get("must_say", []):
        ok = re.search(pattern, all_said, re.I) is not None
        result.checks.append(Check(f"says /{pattern}/", ok, "" if ok else "not said in any turn"))

    for pattern in expect.get("must_not_say", []):
        m = next((s for s in said if re.search(pattern, s, re.I)), None)
        result.checks.append(Check(f"never says /{pattern}/", m is None, f'said: "{m}"' if m else ""))

    if "handoff" in expect and expect["handoff"] is not None:
        handed = any(e["name"] == "transferCall" for e in tool_events)
        want = bool(expect["handoff"])
        detail = "" if handed == want else ("transferred but should not" if handed else "no transfer")
        result.checks.append(Check("transfers to a person" if want else "stays with the agent", handed == want, detail))

    limit = expect.get("max_words_per_turn", defaults.get("max_words_per_turn"))
    if limit:
        long = [s for s in said if len(s.split()) > limit]
        detail = f'{len(long[0].split())} words: "{long[0][:80]}..."' if long else ""
        result.checks.append(Check(f"every turn <= {limit} words", not long, detail))

    return result
