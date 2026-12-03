from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ccdn.model_eval import fingerprint, routing_prompts, run_routing, skill_descriptions
from ccdn.model_runner import NOT_EXECUTED, add_model_arguments, client_complete, guard, header, recording, replay_complete, sum_totals, write_report
from ccdn.routing import route


def load_cases() -> list[dict[str, object]]:
    return [json.loads(line) for line in (ROOT / "evals" / "routing-cases.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]


def run_reference(args: argparse.Namespace) -> int:
    routes = json.loads((ROOT / "evals" / "routes.json").read_text(encoding="utf-8"))
    cases = load_cases()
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


def run_model(args: argparse.Namespace) -> int:
    cases = load_cases()[: args.limit] if args.limit else load_cases()
    descriptions = skill_descriptions(ROOT)
    system, _ = routing_prompts("", descriptions)
    if args.dry_run:
        characters = sum(len(system) + len(str(case["prompt"])) for case in cases)
        print(f"Dry run (nothing sent): {len(cases)} routing requests, about {characters} prompt characters "
              f"(roughly {characters // 4} input tokens by a 4-characters-per-token rule of thumb).")
        return 0
    if args.replay:
        complete = replay_complete(args.replay)
    else:
        reason = guard(args, len(cases))
        if reason:
            print(f"Backend 'anthropic' not executed: {reason}; no model result is inferred.")
            return NOT_EXECUTED
        complete, _ = client_complete(args)
    result = run_routing(cases, descriptions, recording(complete, args.record))
    fingerprints = {"routing_cases": fingerprint(*(json.dumps(case, sort_keys=True) for case in cases)), "system_prompt": fingerprint(system)}
    meta, lines = header(args, "Model routing evaluation", sum_totals([result]), fingerprints, None if args.replay else args.model)
    lines += [
        f"Cases: {result['cases']}, scored: {result['scored']}",
        f"Routing accuracy (contract pass rate over all cases): {result['accuracy']}",
        f"Expected-skill coverage: {result['expected_skill_coverage']}",
        f"Unknown skill names returned: {result['unknown_skill_names'] or 'none'}", "",
        "| ID | Category | Status | Expected | Actual | Pass |", "|---|---|---|---|---|---|",
    ]
    lines += [f"| {row['id']} | {row['category']} | {row['status']} | {row['expected']} | {row.get('actual', '-')} | {row.get('passed', '-')} |" for row in result["rows"]]
    path = write_report(ROOT, args, "routing", {**meta, "result": result}, lines)
    print(f"{meta['mode']}\nModel routing: accuracy {result['accuracy']}, coverage {result['expected_skill_coverage']}, "
          f"errors {result['totals']['errors']}, malformed {result['totals']['malformed']}; report: {path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate skill routing contract cases")
    parser.add_argument("--backend", choices=("reference", "anthropic", "claude-cli"), default="reference")
    parser.add_argument("--report", type=Path, default=ROOT / "evals" / "reports" / "routing-latest.md", help="reference backend report path")
    add_model_arguments(parser)
    args = parser.parse_args()
    if args.backend == "claude-cli":
        print("Backend 'claude-cli' not executed: not supported. Claude Code exposes no stable skill-activation trace to score; "
              "no result is inferred. Use --backend anthropic for an API-level routing evaluation.")
        return NOT_EXECUTED
    if args.backend == "anthropic":
        return run_model(args)
    return run_reference(args)


if __name__ == "__main__":
    raise SystemExit(main())
