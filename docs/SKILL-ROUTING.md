# Skill routing and coordination

## Runtime limitations

Claude Code skill discovery is model-mediated from available names/descriptions and skill instructions. This project has no supported runtime hook that enforces a strict priority list or observes an activation decision. The dataset and `tools/ccdn/routing.py` are a deterministic **reference contract only**. Never claim that passing it proves actual Claude Code selection.

## Selection rules

1. Honor the user's explicit scope or explicit skill request. A negated mention ("do not use X", "don't use the X skill", "never activate X", "avoid X", "without X", "not X") is an exclusion, never a request: X is not activated through the explicit branch or through signal scoring. A separate positive request for X elsewhere in the same prompt ("... afterwards use X") is still honored.
2. Select the narrowest skill that owns the requested outcome, not every skill whose name/keyword appears.
3. Use a specialist for a distinct technical responsibility; keep adjacent skills inactive when their work was not requested.
4. Add multiple skills only for separately requested/necessary work. Typical valid pairs include EF query semantics + measured performance, HTTP contract + integration test, or runtime trace collection + async code remediation.
5. If no skill clearly owns the task, answer normally or ask a focused clarifying question.

## Priority and coordination

- `dotnet-code-review` is the coordinator for full code reviews using the supplied methodology/rulebook. It owns profile/marker detection, applicable rules, deduplication, and verdict.
- Domain specialists own technical semantics within their domain, not a second copy of the complete review. Report a root cause once.
- `api-contract-review` owns consumer-visible HTTP compatibility; Minimal API/ASP.NET skills own implementation semantics.
- `resilience-idempotency` owns safe retries and key contracts for HTTP/external side effects; `messaging-patterns` owns broker redelivery, outbox/inbox, and dead-letter behavior.
- `dependency-audit` owns third-party package risk; `nuget-package-development` owns first-party package design and release.
- `dotnet-diagnostics` owns runtime artifacts/evidence; `async-concurrency` owns code-level task lifecycle and remediation.
- If instructions conflict, obey explicit user scope, then the authoritative project guidelines for guideline review, then local project conventions. State unresolved conflict rather than silently merging incompatible directions.

## Boundary examples

| Prompt intent | Select | Do not activate |
|---|---|---|
| Explain nullable C# syntax | `csharp-best-practices` | `dotnet-code-review` |
| Review changed ASP.NET endpoint for all guideline issues | `dotnet-code-review`, plus relevant specialist only if needed | Unrelated design/performance skills |
| Check whether HTTP status/JSON change breaks clients | `api-contract-review` | Full code review unless explicitly requested |
| EF tracking behavior, no speed concern | `efcore-patterns` | `performance-review` |
| EF query p95 regression with SQL analysis | `efcore-patterns`, `performance-review` | `dotnet-diagnostics` unless runtime evidence is needed |
| Bounded in-process channel without durability | `async-concurrency` | `messaging-patterns` |
| Broker outbox and redelivery | `messaging-patterns`, `efcore-patterns` only for persistence design | `async-concurrency` unless task lifecycle is also requested |
| Payment `POST` retry with a provider idempotency key | `resilience-idempotency` | `messaging-patterns` unless broker delivery is also requested |
| RabbitMQ duplicate delivery and transactional outbox | `messaging-patterns` | `resilience-idempotency` unless HTTP/external-effect retry is also requested |
| HTTP schema/status compatibility only | `api-contract-review` | `resilience-idempotency` unless retry/replay safety is also requested |
| Existing dependency CVE/license audit | `dependency-audit` | `nuget-package-development` |
| Create a NuGet package and assess its new dependency | `nuget-package-development`, `dependency-audit` | `dotnet-migration` unless TFM upgrade is requested |
| Prepare a commit message only | `git-commit` | `dotnet-code-review`; do not commit |

## Evaluation

`evals/routes.json` holds ownership/signals and `evals/routing-cases.jsonl` tests 109 positive, negative, explicit, ambiguous, boundary, multi-skill, and regression cases across 21 skills. Run `python evals/run_routing_eval.py --backend reference`. See [evaluation levels and limits](../evals/README.md). LLM-based and real Claude Code integration results must be separately labeled and must never be reported as deterministic contract results.

Reference-router negation limit: a negation cue (do not, don't, never, avoid, without, not) is recognized only when it directly precedes one skill name, with only an optional use/using/select/activate/invoke/run verb, "the", and "skill" in between. In negated lists such as "not X or Y", only X is treated as negated.