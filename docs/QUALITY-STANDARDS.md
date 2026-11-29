# Quality standards

## Skill quality

- Every `SKILL.md` has `name` matching its directory and a concise `description` with activation and non-activation boundaries.
- Include purpose, scope, when/not to use, required context, workflow, decision rules, output format, mistakes, edge cases, examples, scenarios, and related skills.
- Keep each skill focused; C# examples should reflect actual framework behavior, show an incorrect and better approach where useful, and explain the trade-off.
- Related-skill guidance must describe coordination, not merely list keywords. Avoid claiming Claude Code supports a repository-enforced router.

## .NET accuracy

- Verify target framework, language version, package/provider version, and hosting model before using version-specific APIs.
- Distinguish runtime support lifecycle from supplied project rules. Dated rulebooks are authoritative for their Rule IDs, but not a substitute for current vendor support statements.
- Preserve correct DI ownership, cancellation, disposal, database/provider semantics, API compatibility, and security boundaries.
- Do not claim benchmarks, tests, builds, scanner results, or production behavior without actual evidence.

## Code review constraints

- Read both review references. Detect the profile and actual markers; apply only supported rules and exceptions.
- Never invent IDs, report deprecated `†` rules or informational rules as findings, or duplicate analyzer-reported issues.
- Use the fixed severity/verdict logic and prescribed output. Missing context is not a defect; unsupported risks are clearly labeled without a fabricated ID.

## Evaluation and automation

- Dataset IDs are unique; cases include prompt, expected/forbidden skills, category, and rationale.
- Positive coverage includes every skill; negative cases challenge incidental keywords; multi-skill cases state distinct responsibilities.
- Deterministic reference results, LLM evaluation, and real Claude Code integration are separate evidence classes.
- Validators must fail nonzero with actionable errors; no placeholder checks or empty success scripts.

## Change checklist

1. Make a minimal focused change and update relevant examples, routing cases, docs, and tests.
2. Run `scripts/test-all.ps1` on Windows or `bash scripts/test-all.sh` on Unix-like systems.
3. Inspect the generated routing report and all test failures; do not weaken assertions to pass.
4. Update `CHANGELOG.md` and `VERSION` for release changes; package only after checks pass.