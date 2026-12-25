import json
from pathlib import Path

from evals.agents import ReplayAgent
from evals.report import scorecard
from evals.scoring import score

ROOT = Path(__file__).resolve().parents[1]
SUITE = json.loads((ROOT / "evals" / "scenarios.json").read_text())


def run_replay():
    agent = ReplayAgent(ROOT / "samples" / "replay" / "transcripts.json")
    return {s["id"]: score(s, agent.run(s), SUITE["defaults"]) for s in SUITE["scenarios"]}


def test_suite_has_10_to_15_calls_with_unique_ids():
    ids = [s["id"] for s in SUITE["scenarios"]]
    assert 10 <= len(ids) <= 15 and len(ids) == len(set(ids))


def test_replay_catches_exactly_the_two_seeded_mistakes():
    results = run_replay()
    failed = {k for k, r in results.items() if not r.passed}
    assert failed == {"order_zip_mismatch", "angry_caller"}
    angry = {c.name for c in results["angry_caller"].checks if not c.passed}
    assert angry == {"transfers to a person", "every turn <= 40 words"}


def test_spoken_order_ids_match_expected_args():
    sc = {"id": "x", "expect": {"tools": [{"name": "lookup_order", "args": {"order_id": "MC-1042"}}]}}
    t = [{"role": "tool", "name": "lookup_order", "args": {"order_id": "mc 1042"}, "result": ""}]
    assert score(sc, t).passed


def test_wrong_args_are_reported():
    sc = {"id": "x", "expect": {"tools": [{"name": "lookup_order", "args": {"zip_code": "89101"}}]}}
    t = [{"role": "tool", "name": "lookup_order", "args": {"zip_code": "12345"}, "result": ""}]
    r = score(sc, t)
    assert not r.passed and "12345" in r.checks[0].detail


def test_unwanted_transfer_fails():
    sc = {"id": "x", "expect": {"handoff": False}}
    t = [{"role": "tool", "name": "transferCall", "args": {}, "result": ""}]
    assert score(sc, t).checks[0].detail == "transferred but should not"


def test_scorecard_lists_failures():
    md = scorecard(list(run_replay().values()), "replay")
    assert "11 of 13 calls passed" in md and "## What failed" in md
