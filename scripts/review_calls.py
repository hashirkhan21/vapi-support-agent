"""Review logged calls and list where the agent struggles.

    python scripts/review_calls.py logs/calls.jsonl            # what the webhook writes
    python scripts/review_calls.py --raw reports.json          # a JSON list of Vapi end-of-call reports

Flags per call: long agent turns, the agent asking callers to repeat
themselves, early hang-ups, failed success evaluations and transfers.
These are the calls worth listening to first.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.calllog import flatten_report  # noqa: E402

REPEAT = re.compile(r"(say that again|repeat|didn't catch|did not catch|sorry, what|come again)", re.I)
LONG_TURN_WORDS = 40
EARLY_HANGUP_SECONDS = 20


def load(path: Path, raw: bool) -> list[dict]:
    if raw:
        return [flatten_report(r) for r in json.loads(path.read_text(encoding="utf-8"))]
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def flags_for(rec: dict) -> list[str]:
    flags = []
    agent_turns = [m["text"] for m in rec.get("messages", []) if m.get("role") == "assistant"]
    long = [t for t in agent_turns if len(t.split()) > LONG_TURN_WORDS]
    if long:
        flags.append(f"{len(long)} long agent turn(s)")
    repeats = sum(bool(REPEAT.search(t)) for t in agent_turns)
    if repeats >= 2:
        flags.append(f"asked the caller to repeat {repeats}x")
    dur = rec.get("duration_seconds")
    if rec.get("ended_reason") == "customer-ended-call" and dur is not None and dur < EARLY_HANGUP_SECONDS:
        flags.append(f"caller hung up after {dur:.0f}s")
    if str(rec.get("success")).lower() == "false":
        flags.append("success evaluation failed")
    if rec.get("transferred"):
        flags.append("transferred")
    return flags


def review(records: list[dict]) -> str:
    n = len(records)
    if not n:
        return "No calls logged yet.\n"
    durations = [r["duration_seconds"] for r in records if r.get("duration_seconds") is not None]
    transfers = sum(bool(r.get("transferred")) for r in records)
    reasons = Counter(r.get("ended_reason") or "unknown" for r in records)
    tools = Counter(t for r in records for t in r.get("tools_used") or [])
    lines = [
        "# Call review",
        "",
        f"- **Calls:** {n}",
        f"- **Average length:** {sum(durations) / len(durations):.0f} seconds" if durations else "- **Average length:** unknown",
        f"- **Transferred to a person:** {transfers} ({transfers / n:.0%})",
        "- **How calls ended:** " + ", ".join(f"{k} {v}" for k, v in reasons.most_common()),
        "- **Tools used:** " + (", ".join(f"{k} {v}" for k, v in tools.most_common()) or "none"),
        "",
        "## Calls to listen to first",
        "",
    ]
    flagged = [(r, flags_for(r)) for r in records]
    flagged = [(r, f) for r, f in flagged if any(x != "transferred" for x in f)]
    if not flagged:
        lines.append("Nothing stood out.")
    for r, f in flagged:
        summary = (r.get("summary") or "").strip()
        lines.append(f"- **{r.get('call_id') or 'call'}**: {'; '.join(f)}" + (f". Summary: {summary}" if summary else ""))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path")
    ap.add_argument("--raw", action="store_true", help="path is a JSON list of Vapi end-of-call reports")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    md = review(load(Path(args.path), args.raw))
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
