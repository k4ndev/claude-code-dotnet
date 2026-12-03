"""Compare a model without skills (baseline) and with the case's skill on the same review tasks.

Real runs are paid and opt-in (see --help and evals/README.md). Without the required flags and API key the run is
reported as not executed (exit 2); nothing is inferred.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ccdn.guideline import load_guideline
from ccdn.model_eval import CONDITIONS, QUALITY_SYSTEM, fingerprint, load_quality_cases, quality_prompts, run_quality, skill_descriptions
from ccdn.model_runner import NOT_EXECUTED, add_model_arguments, client_complete, guard, header, recording, replay_complete, sum_totals, write_report

CASES = ROOT / "evals" / "model" / "quality-cases.jsonl"


def main() -> int:
    parser = argparse.ArgumentParser(description="Baseline vs skill-guided review quality on fixed cases")
    parser.add_argument("--conditions", default=",".join(CONDITIONS), help="comma-separated subset of: " + ", ".join(CONDITIONS))
    parser.add_argument("--skills", help="comma-separated skill filter (default: all skills in the case file)")
    add_model_arguments(parser)
    args = parser.parse_args()
    conditions = [name for name in args.conditions.split(",") if name]
    if not conditions or set(conditions) - set(CONDITIONS):
        parser.error(f"--conditions must be a subset of {', '.join(CONDITIONS)}")

    cases = load_quality_cases(CASES, skill_descriptions(ROOT))
    if args.skills:
        wanted = set(args.skills.split(","))
        cases = [case for case in cases if case.skill in wanted]
    if args.limit:
        cases = cases[: args.limit]
    if not cases:
        parser.error("no cases selected")
    planned = len(cases) * len(conditions)

    if args.dry_run:
        for condition in conditions:
            characters = sum(len(system) + len(user) for system, user in (quality_prompts(case, condition, ROOT) for case in cases))
            print(f"Dry run (nothing sent): {condition}: {len(cases)} requests, about {characters} prompt characters "
                  f"(roughly {characters // 4} input tokens by a 4-characters-per-token rule of thumb).")
        print(f"Planned requests without retries: {planned}; each retry also counts against --max-requests.")
        return 0
    if args.replay:
        complete = replay_complete(args.replay)
    else:
        reason = guard(args, planned)
        if reason:
            print(f"Quality evaluation not executed: {reason}; no model result is inferred.")
            return NOT_EXECUTED
        complete, _ = client_complete(args)

    guideline = load_guideline(ROOT)
    valid_rule_ids = frozenset(guideline.ids - guideline.deprecated)
    results = run_quality(cases, conditions, ROOT, recording(complete, args.record), valid_rule_ids)
    fingerprints = {
        "quality_cases": fingerprint(CASES.read_text(encoding="utf-8")),
        "base_system_prompt": fingerprint(QUALITY_SYSTEM),
        "skill_contexts": fingerprint(*(quality_prompts(case, "skill", ROOT)[0] for case in cases)),
    }
    meta, lines = header(args, "Baseline vs skill review evaluation", sum_totals(list(results.values())), fingerprints, None if args.replay else args.model)
    lines += [
        "Both conditions use the same model, parameters, task instructions, output schema and user message; only the skill",
        "condition adds the case's SKILL.md, examples.md and (for dotnet-code-review) the supplied references to the system prompt.", "",
        "| Condition | Scored/cases | Precision | Recall | TP | FP | FN | Controls with false alarm | Fabricated rule IDs | Misattributed rule IDs | Errors | Malformed |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for condition, data in results.items():
        totals = data["totals"]
        lines.append(f"| {condition} | {data['scored']}/{data['cases']} | {data['precision']} | {data['recall']} | {data['tp']} | {data['fp']} | {data['fn']} | "
                     f"{data['controls_with_false_alarm']}/{data['controls']} | {data['fabricated_rule_ids'] or 'none'} | {data['misattributed_rule_ids'] or 'none'} | "
                     f"{totals['errors']} | {totals['malformed']} |")
    lines += ["", "## Per case", "", "| Condition | Case | Skill | Kind | Status | TP | FP | FN | Fabricated IDs |", "|---|---|---|---|---|---|---|---|---|"]
    for condition, data in results.items():
        lines += [f"| {condition} | {row['id']} | {row['skill']} | {row['kind']} | {row['status']} | {row.get('tp', '-')} | {row.get('fp', '-')} | {row.get('fn', '-')} | "
                  f"{row.get('fabricated_rule_ids') or '-'} |" for row in data["rows"]]
    path = write_report(ROOT, args, "quality", {**meta, "results": results}, lines)
    print(meta["mode"])
    for condition, data in results.items():
        print(f"{condition}: precision {data['precision']}, recall {data['recall']}, controls with false alarm "
              f"{data['controls_with_false_alarm']}/{data['controls']}, fabricated rule IDs {len(data['fabricated_rule_ids'])}, "
              f"errors {data['totals']['errors']}, malformed {data['totals']['malformed']}")
    print(f"Report: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
