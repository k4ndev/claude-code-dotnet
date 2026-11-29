# Contributing

## Before changing a skill

1. Read the skill's current `SKILL.md`, examples, related skills, and authoritative project references.
2. Confirm the responsibility is not already owned by another skill. If considering a new skill, document its independent scope, anti-scope, and routing boundary first.
3. Keep the description concise and explicit about when not to use the skill; Claude Code selection is model-mediated, not enforced by this repository.

## Skill requirements

Each skill must follow the sections and technical quality rules in [QUALITY-STANDARDS.md](docs/QUALITY-STANDARDS.md). Include realistic C# examples and positive/negative/boundary scenarios. Version-specific claims must name the framework/package assumptions. For `dotnet-code-review`, never alter the supplied references to make a generic recommendation appear authoritative.

## Routing cases

Add natural-language cases to `evals/routing-cases.jsonl` with unique IDs, full prompts, expected/forbidden skill lists, category, and explanation. Update `evals/routes.json` if ownership/signals changed. A deterministic evaluation pass is not evidence that Claude Code selected a skill; keep model/integration claims separately labeled.

## Validation

Use Python 3.10+ and the standard library. Run `scripts/test-all.ps1` on Windows or `bash scripts/test-all.sh` on Linux/macOS. If .NET SDK is installed, the script also parses C# fences with Roslyn. Fix the root cause of failures; do not skip, weaken, or delete assertions.

## Pull requests

Keep changes focused, include tests/docs/examples, state commands and actual results, and update `CHANGELOG.md`/`VERSION` when preparing a release. Do not commit generated dumps, credentials, local caches, or unreviewed benchmark claims.