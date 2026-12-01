from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ccdn.routing import route


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate skill routing contract cases")
    parser.add_argument("--backend", choices=("reference", "anthropic", "claude-cli"), default="reference")
    parser.add_argument("--report", type=Path, default=ROOT / "evals" / "reports" / "routing-latest.md")
    args = parser.parse_args()
    if args.backend != "reference":
        requirement = "ANTHROPIC_API_KEY and an implemented API adapter" if args.backend == "anthropic" else "Claude Code CLI"
        print(f"Backend {args.backend!r} not executed: requires {requirement}; no model result is inferred.")
        return 2
    routes = json.loads((ROOT / "evals" / "routes.json").read_text(encoding="utf-8"))
    cases = [json.loads(line) for line in (ROOT / "evals" / "routing-cases.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    failures: list[str] = []
    rows = []
    for case in cases:
        actual = route(case["prompt"], routes)
        expected = set(case.get("expected", []))
        forbidden = set(case.get("forbidden", []))
        acceptable = set(case.get("acceptable", []))
        missing = expected - set(actual)
        prohibited = forbidden & set(actual)
        unexpected = set(actual) - expected - acceptable
        passed = not missing and not prohibited and not unexpected
        if not passed:
            failures.append(case["id"])
        rows.append((case["id"], case["category"], passed, sorted(expected), actual, sorted(forbidden)))
    total = len(rows)
    passed_count = total - len(failures)
    report = ["# Routing evaluation report", "", f"Backend: deterministic reference router", f"Cases: {total}", f"Passed: {passed_count}", f"Failed: {len(failures)}", "", "| ID | Category | Result | Expected | Actual | Forbidden |", "|---|---|---|---|---|---|"]
    report.extend(f"| {i} | {category} | {'PASS' if ok else 'FAIL'} | {expected} | {actual} | {forbidden} |" for i, category, ok, expected, actual, forbidden in rows)
    report_path = args.report.resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    # LF on every platform, so a report generated on Windows matches the repository's eol=lf checkout.
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
    # The report may live outside the repository (for example a CI artifact directory).
    shown = report_path.relative_to(ROOT) if report_path.is_relative_to(ROOT) else report_path
    print(f"Reference routing contract: {passed_count}/{total} passed; report: {shown}")
    if failures:
        print("Failed cases: " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())