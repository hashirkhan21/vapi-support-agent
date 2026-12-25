"""Run the scripted test calls and score them.

    python scripts/run_evals.py --backend openai          # needs OPENAI_API_KEY
    python scripts/run_evals.py --backend replay --transcripts samples/replay/transcripts.json
    python scripts/run_evals.py --backend openai --only billing_dispute

Exit code is 1 when any call fails (use --no-fail to always exit 0), so it can
gate a prompt change in CI.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evals.agents import OpenAIChatAgent, ReplayAgent  # noqa: E402
from evals.report import scorecard  # noqa: E402
from evals.scoring import score  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--backend", choices=["openai", "replay"], default="replay")
    ap.add_argument("--scenarios", default=str(ROOT / "evals" / "scenarios.json"))
    ap.add_argument("--transcripts", default=str(ROOT / "samples" / "replay" / "transcripts.json"))
    ap.add_argument("--only", action="append", help="scenario id (repeatable)")
    ap.add_argument("--out", help="write the markdown scorecard here")
    ap.add_argument("--save-transcripts", help="write the produced transcripts as JSON here")
    ap.add_argument("--no-fail", action="store_true")
    args = ap.parse_args(argv)

    suite = json.loads(Path(args.scenarios).read_text(encoding="utf-8"))
    scenarios = [s for s in suite["scenarios"] if not args.only or s["id"] in args.only]
    agent = OpenAIChatAgent() if args.backend == "openai" else ReplayAgent(Path(args.transcripts))
    if args.backend == "openai" and not agent.api_key:
        print("Set OPENAI_API_KEY to run against a live model.", file=sys.stderr)
        return 2

    results, produced = [], {}
    for sc in scenarios:
        transcript = agent.run(sc)
        produced[sc["id"]] = transcript
        r = score(sc, transcript, suite.get("defaults"))
        results.append(r)
        print(f"{'PASS' if r.passed else 'FAIL'}  {sc['id']:<24} {sum(c.passed for c in r.checks)}/{len(r.checks)}")
        for c in r.checks:
            if not c.passed:
                print(f"      - {c.name}: {c.detail}")

    label = f"{args.backend} backend" + (f" ({agent.model})" if args.backend == "openai" else "")
    md = scorecard(results, label)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.save_transcripts:
        Path(args.save_transcripts).write_text(json.dumps(produced, indent=2), encoding="utf-8")
    passed = sum(r.passed for r in results)
    print(f"\n{passed}/{len(results)} calls passed")
    return 0 if args.no_fail or passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
