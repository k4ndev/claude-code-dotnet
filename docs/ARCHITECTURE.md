# Architecture

## Discovery model

Each skill is an Agent Skill directory under `skills/<id>/` with a `SKILL.md` frontmatter `name` and short `description`, followed by actionable instructions. Claude Code uses skill metadata to decide relevance and loads the skill instructions when selected; this repository does not run as a separate routing daemon and cannot force a model to select a skill. Keep the skill body focused and companion examples in `examples.md` or references.

## Responsibilities

The 21 skills are deliberately separated by ownership:

- **Review and risk:** `dotnet-code-review` coordinates guideline review; `security-audit` owns security threat paths; `api-contract-review` owns HTTP compatibility.
- **Framework/data:** `aspnetcore-patterns`, `minimal-api-patterns`, and `efcore-patterns` own their respective framework semantics.
- **Design:** `csharp-best-practices`, `clean-architecture`, `solid-principles`, and `design-patterns` cover language, project boundaries, class design, and pattern choice.
- **Runtime and operations:** `async-concurrency`, `dotnet-diagnostics`, `performance-review`, `logging-observability`, `messaging-patterns`, and `resilience-idempotency` cover distinct execution/design/evidence concerns. `resilience-idempotency` owns HTTP/external-side-effect replay safety; `messaging-patterns` owns broker redelivery and outbox/inbox.
- **Quality and lifecycle:** `testing-quality`, `dependency-audit`, `dotnet-migration`, `nuget-package-development`, and `git-commit` own tests, existing dependencies, framework upgrades, first-party packages, and Git workflow.

## Code review authorities

`skills/dotnet-code-review/references/SKILLS 1.md` defines HOW: process, priority, severity, output, and verdict. `guidline.en.md` defines WHAT: rule IDs, family/profile applicability, markers, and exceptions. Both remain authoritative and are read before each guideline review. Filename and terminology discrepancies are mapped in the skill, not “fixed” by replacing their contents. Review findings require evidence and applicable rules; unsupported risks are clearly labeled as general engineering concerns.

## Routing architecture

`evals/routes.json` records ownership, signals, anti-signals, deferrals, and coordination policy. `tools/ccdn/routing.py` is a deterministic reference implementation used to test that contract. It is intentionally not an emulation of Claude Code or a claim about model behavior. See [Skill routing](SKILL-ROUTING.md).

## Validation architecture

Python standard-library code validates metadata, required sections, local links, JSON/JSONL, route references/coverage, and guideline rule IDs. `tools/snippet-check` uses the Roslyn parser assemblies shipped with the installed .NET SDK to check C# syntax fences without compiling context-dependent samples. Unit and contract checks are invoked by cross-platform scripts and CI.

## Additional skill decisions

`dotnet-diagnostics` and `nuget-package-development` were added because runtime artifact collection and first-party library release engineering have independent workflows and safety/compatibility contracts. `resilience-idempotency` now owns the distinct outbound HTTP/external-effect retry and deduplication contract; broker redelivery remains with `messaging-patterns`. Other candidate additions were deferred: broad architecture review overlaps `clean-architecture`/`dotnet-code-review`; refactoring is a task mode across domain skills; configuration review is covered by ASP.NET/security/review; Docker/cloud-native/cache/distributed-systems work overlaps operations/framework skills and would need clearer independent demand. Do not add a candidate without measured routing need and distinct ownership.