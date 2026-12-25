"""Write a scorecard (markdown) from scenario results."""

from __future__ import annotations

from evals.scoring import ScenarioResult


def scorecard(results: list[ScenarioResult], label: str) -> str:
    passed = sum(r.passed for r in results)
    checks = [c for r in results for c in r.checks]
    lines = [
        f"# Scorecard: {label}",
        "",
        f"**{passed} of {len(results)} calls passed** ({sum(c.passed for c in checks)} of {len(checks)} checks).",
        "",
        "| Call | Result | Checks |",
        "| --- | --- | --- |",
    ]
    for r in results:
        ok = sum(c.passed for c in r.checks)
        lines.append(f"| {r.title} | {'PASS' if r.passed else 'FAIL'} | {ok}/{len(r.checks)} |")
    failed = [r for r in results if not r.passed]
    if failed:
        lines += ["", "## What failed", ""]
        for r in failed:
            for c in r.checks:
                if not c.passed:
                    lines.append(f"- **{r.title}**: {c.name}: {c.detail}")
    return "\n".join(lines) + "\n"
