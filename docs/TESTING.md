# Testing and verification

## Local checks

- Bash: `bash scripts/test-all.sh`
- Windows PowerShell: `scripts\test-all.ps1`
- Python only: `python tools/validate.py`, `python -m unittest discover -s tests -v`, and `python evals/run_routing_eval.py --backend reference`
- Optional C# snippets: `dotnet run --project tools/snippet-check -- skills`

The validator checks frontmatter, skill names/sections/examples, cross-reference links, JSON/JSONL validity, duplicate IDs, skill references, positive routing coverage, and review-fixture consistency. The unit tests include negative fixtures to prove failures are detected. C# snippet validation is syntax-only: snippets may depend on project types and are not all compiled as standalone applications.

Frontmatter is parsed by a dependency-free restricted grammar (`tools/ccdn/frontmatter.py`), not a full YAML parser: one `key: value` per line with a plain, single-quoted or double-quoted scalar; blank and full-line `#` comment lines are ignored. Anything else is rejected with the file and line number instead of being misread: indented or continuation lines, flow collections, block scalars (`>`, `|`), anchors/tags and other indicator characters at the start of a plain value, unbalanced or mismatched quotes, and plain values containing `: ` or ` #`. Quote such values instead.

`tests/test_regressions.py` executes `scripts/link-skills.sh` in a temporary copy (all skills, a trailing-comma selection, and an unknown skill). It needs Bash: on Windows it uses Git Bash and deliberately ignores the `System32\bash.exe` WSL launcher; if no usable Bash exists, those tests are reported as skipped, not passed. On Windows without symlink privileges Git Bash may copy directories instead of creating symlinks; the tests assert installed skills, not the link type.

## Routing evaluation layers

1. Deterministic route contract: validates the reference algorithm and dataset expectations.
2. LLM-based evaluation: future adapter should use identical cases and record provider/model/configuration.
3. Real Claude Code integration: not currently implemented; skill activation is model-selected and the repository cannot claim it from deterministic test results.

## Review regression fixtures

`evals/review-fixtures/` stores a minimal changed-code fixture and an expected-output record (profile, markers, rule IDs, severities, verdict, rationale). The record is validated for internal consistency against the rulebook; it is not executed against a reviewer, so no behavioural review coverage is claimed. The validator checks known fields, the profile and rulebook flags, that IDs exist and are not deprecated, family applicability (§0 matrix and flags), one valid severity per ID, that no MAY or profile-excluded rule is expected, the SHOULD severity ceiling (after `Profile:` level/severity overrides), the `SKILLS 1.md` §7 verdict table for the worst severity, and a non-empty rationale. Reviewers still decide applicability and severity from the full references. Never accept invented IDs or treat this fixture set as a substitute for the methodology.
