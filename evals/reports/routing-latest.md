# Routing evaluation report

Backend: deterministic reference router
Cases: 109
Passed: 109
Failed: 0

| ID | Category | Result | Expected | Actual | Forbidden |
|---|---|---|---|---|---|
| positive-review-guideline | positive | PASS | ['dotnet-code-review'] | ['dotnet-code-review'] | [] |
| positive-csharp-language | positive | PASS | ['csharp-best-practices'] | ['csharp-best-practices'] | [] |
| positive-aspnet-middleware | positive | PASS | ['aspnetcore-patterns'] | ['aspnetcore-patterns'] | [] |
| positive-minimal-endpoint | positive | PASS | ['minimal-api-patterns'] | ['minimal-api-patterns'] | [] |
| positive-efcore-query | positive | PASS | ['efcore-patterns'] | ['efcore-patterns'] | [] |
| positive-clean-boundary | positive | PASS | ['clean-architecture'] | ['clean-architecture'] | [] |
| positive-solid-pressure | positive | PASS | ['solid-principles'] | ['solid-principles'] | [] |
| positive-design-strategy | positive | PASS | ['design-patterns'] | ['design-patterns'] | [] |
| positive-async-race | positive | PASS | ['async-concurrency'] | ['async-concurrency'] | [] |
| positive-security-idor | positive | PASS | ['security-audit'] | ['security-audit'] | [] |
| positive-performance-p95 | positive | PASS | ['performance-review'] | ['performance-review'] | [] |
| positive-test-flaky | positive | PASS | ['testing-quality'] | ['testing-quality'] | [] |
| positive-api-contract | positive | PASS | ['api-contract-review'] | ['api-contract-review'] | [] |
| positive-dependency-audit | positive | PASS | ['dependency-audit'] | ['dependency-audit'] | [] |
| positive-observability | positive | PASS | ['logging-observability'] | ['logging-observability'] | [] |
| positive-messaging-outbox | positive | PASS | ['messaging-patterns'] | ['messaging-patterns'] | [] |
| positive-migration-net10 | positive | PASS | ['dotnet-migration'] | ['dotnet-migration'] | [] |
| positive-git-message | positive | PASS | ['git-commit'] | ['git-commit'] | [] |
| positive-diagnostics-counters | positive | PASS | ['dotnet-diagnostics'] | ['dotnet-diagnostics'] | [] |
| positive-nuget-author | positive | PASS | ['nuget-package-development'] | ['nuget-package-development'] | [] |
| negative-unrelated-math | negative | PASS | [] | [] | [] |
| negative-general-history | negative | PASS | [] | [] | [] |
| negative-basic-git-concept | negative | PASS | [] | [] | [] |
| negative-json-standard | negative | PASS | [] | [] | [] |
| negative-simple-arithmetic | negative | PASS | [] | [] | [] |
| negative-product-copy | negative | PASS | [] | [] | [] |
| negative-calendar-question | negative | PASS | [] | [] | [] |
| negative-generic-translation | negative | PASS | [] | [] | [] |
| negative-file-format | negative | PASS | [] | [] | [] |
| negative-generic-cooking | negative | PASS | [] | [] | [] |
| negative-keyword-csharp-mention | negative | PASS | [] | [] | [] |
| negative-keyword-api-mention | negative | PASS | [] | [] | [] |
| negative-keyword-package-mention | negative | PASS | [] | [] | [] |
| negative-no-code-commit | negative | PASS | [] | [] | [] |
| negative-unrelated-dotnet-word | negative | PASS | [] | [] | [] |
| negative-review-of-writing | negative | PASS | [] | [] | [] |
| negative-benchmark-general | negative | PASS | [] | [] | [] |
| negative-security-general | negative | PASS | [] | [] | [] |
| negative-test-general | negative | PASS | [] | [] | [] |
| negative-migration-general | negative | PASS | [] | [] | [] |
| explicit-review-skill | explicit | PASS | ['dotnet-code-review'] | ['dotnet-code-review'] | [] |
| explicit-csharp-skill | explicit | PASS | ['csharp-best-practices'] | ['csharp-best-practices'] | [] |
| explicit-aspnet-skill | explicit | PASS | ['aspnetcore-patterns'] | ['aspnetcore-patterns'] | [] |
| explicit-minimal-skill | explicit | PASS | ['minimal-api-patterns'] | ['minimal-api-patterns'] | [] |
| explicit-ef-skill | explicit | PASS | ['efcore-patterns'] | ['efcore-patterns'] | [] |
| explicit-clean-skill | explicit | PASS | ['clean-architecture'] | ['clean-architecture'] | [] |
| explicit-solid-skill | explicit | PASS | ['solid-principles'] | ['solid-principles'] | [] |
| explicit-pattern-skill | explicit | PASS | ['design-patterns'] | ['design-patterns'] | [] |
| explicit-async-skill | explicit | PASS | ['async-concurrency'] | ['async-concurrency'] | [] |
| explicit-security-skill | explicit | PASS | ['security-audit'] | ['security-audit'] | [] |
| explicit-performance-skill | explicit | PASS | ['performance-review'] | ['performance-review'] | [] |
| explicit-testing-skill | explicit | PASS | ['testing-quality'] | ['testing-quality'] | [] |
| explicit-api-skill | explicit | PASS | ['api-contract-review'] | ['api-contract-review'] | [] |
| explicit-dependency-skill | explicit | PASS | ['dependency-audit'] | ['dependency-audit'] | [] |
| explicit-logging-skill | explicit | PASS | ['logging-observability'] | ['logging-observability'] | [] |
| explicit-messaging-skill | explicit | PASS | ['messaging-patterns'] | ['messaging-patterns'] | [] |
| explicit-migration-skill | explicit | PASS | ['dotnet-migration'] | ['dotnet-migration'] | [] |
| explicit-git-skill | explicit | PASS | ['git-commit'] | ['git-commit'] | [] |
| explicit-diagnostics-skill | explicit | PASS | ['dotnet-diagnostics'] | ['dotnet-diagnostics'] | [] |
| explicit-nuget-skill | explicit | PASS | ['nuget-package-development'] | ['nuget-package-development'] | [] |
| ambiguous-minimal-contract | ambiguous | PASS | ['api-contract-review'] | ['api-contract-review'] | [] |
| ambiguous-ef-query-performance | ambiguous | PASS | ['efcore-patterns'] | ['efcore-patterns'] | ['performance-review'] |
| ambiguous-background-worker-channel | ambiguous | PASS | ['async-concurrency'] | ['async-concurrency'] | ['messaging-patterns'] |
| ambiguous-message-latency | ambiguous | PASS | ['performance-review'] | ['performance-review'] | [] |
| ambiguous-package-semantver | ambiguous | PASS | ['nuget-package-development'] | ['nuget-package-development'] | ['dependency-audit'] |
| ambiguous-vulnerable-broker-package | ambiguous | PASS | ['dependency-audit'] | ['dependency-audit'] | ['messaging-patterns'] |
| ambiguous-runtime-async-hang | ambiguous | PASS | ['dotnet-diagnostics'] | ['dotnet-diagnostics'] | [] |
| ambiguous-project-boundary-class | ambiguous | PASS | ['clean-architecture'] | ['clean-architecture'] | ['solid-principles'] |
| ambiguous-security-vs-contract | ambiguous | PASS | ['security-audit'] | ['security-audit'] | [] |
| ambiguous-review-security-coordinator | ambiguous | PASS | ['dotnet-code-review', 'security-audit'] | ['dotnet-code-review', 'security-audit'] | [] |
| multi-ef-performance | multi-skill | PASS | ['efcore-patterns', 'performance-review'] | ['efcore-patterns', 'performance-review'] | [] |
| multi-review-security | multi-skill | PASS | ['dotnet-code-review', 'security-audit'] | ['dotnet-code-review', 'security-audit'] | [] |
| multi-minimal-contract | multi-skill | PASS | ['api-contract-review', 'minimal-api-patterns'] | ['api-contract-review', 'minimal-api-patterns'] | [] |
| multi-async-diagnostics | multi-skill | PASS | ['async-concurrency', 'dotnet-diagnostics'] | ['async-concurrency', 'dotnet-diagnostics'] | [] |
| multi-message-ef | multi-skill | PASS | ['efcore-patterns', 'messaging-patterns'] | ['efcore-patterns', 'messaging-patterns'] | [] |
| multi-migration-dependencies | multi-skill | PASS | ['dependency-audit', 'dotnet-migration'] | ['dependency-audit', 'dotnet-migration'] | [] |
| multi-package-dependency | multi-skill | PASS | ['dependency-audit', 'nuget-package-development'] | ['dependency-audit', 'nuget-package-development'] | [] |
| multi-test-contract | multi-skill | PASS | ['api-contract-review', 'testing-quality'] | ['api-contract-review', 'testing-quality'] | [] |
| multi-message-telemetry | multi-skill | PASS | ['logging-observability', 'messaging-patterns'] | ['logging-observability', 'messaging-patterns'] | [] |
| multi-perf-runtime | multi-skill | PASS | ['dotnet-diagnostics', 'performance-review'] | ['dotnet-diagnostics', 'performance-review'] | [] |
| boundary-ef-no-perf | boundary | PASS | ['efcore-patterns'] | ['efcore-patterns'] | ['performance-review'] |
| boundary-general-language | boundary | PASS | ['csharp-best-practices'] | ['csharp-best-practices'] | ['dotnet-code-review'] |
| boundary-mvc-not-minimal | boundary | PASS | ['aspnetcore-patterns'] | ['aspnetcore-patterns'] | ['minimal-api-patterns'] |
| boundary-api-not-full-review | boundary | PASS | ['api-contract-review'] | ['api-contract-review'] | ['dotnet-code-review'] |
| boundary-async-no-dump | boundary | PASS | ['async-concurrency'] | ['async-concurrency'] | ['dotnet-diagnostics'] |
| boundary-commit-message-only | boundary | PASS | ['git-commit'] | ['git-commit'] | ['dotnet-code-review'] |
| boundary-security-vs-contract | boundary | PASS | ['api-contract-review'] | ['api-contract-review'] | ['security-audit'] |
| boundary-dependency-vs-authoring | boundary | PASS | ['dependency-audit'] | ['dependency-audit'] | ['nuget-package-development'] |
| boundary-messaging-vs-channel | boundary | PASS | ['async-concurrency'] | ['async-concurrency'] | ['messaging-patterns'] |
| boundary-diagnostics-vs-performance | boundary | PASS | ['dotnet-diagnostics'] | ['dotnet-diagnostics'] | ['performance-review'] |
| regression-signal-incidental-api | regression | PASS | [] | [] | [] |
| regression-no-generic-skill-catchall | regression | PASS | [] | [] | [] |
| regression-explicit-review-not-csharp | regression | PASS | ['dotnet-code-review'] | ['dotnet-code-review'] | ['csharp-best-practices'] |
| regression-no-review-on-commit | regression | PASS | ['git-commit'] | ['git-commit'] | ['dotnet-code-review'] |
| regression-not-eol-guess | regression | PASS | ['dotnet-migration'] | ['dotnet-migration'] | [] |
| regression-do-not-confuse-nuget | regression | PASS | ['nuget-package-development'] | ['nuget-package-development'] | ['dependency-audit'] |
| regression-no-model-claim | regression | PASS | ['dotnet-diagnostics'] | ['dotnet-diagnostics'] | [] |
| regression-guideline-filenames | regression | PASS | ['dotnet-code-review'] | ['dotnet-code-review'] | [] |
| regression-no-duplicate-review | regression | PASS | ['dotnet-code-review', 'security-audit'] | ['dotnet-code-review', 'security-audit'] | [] |
| regression-data-dump-sensitivity | regression | PASS | ['dotnet-diagnostics'] | ['dotnet-diagnostics'] | [] |
| explicit-negated-skill-mixed | explicit | PASS | ['dotnet-code-review'] | ['dotnet-code-review'] | ['security-audit'] |
| regression-negated-skill-scored | regression | PASS | ['dotnet-code-review'] | ['dotnet-code-review'] | ['security-audit'] |
| regression-negated-skill-apostrophe | regression | PASS | ['nuget-package-development'] | ['nuget-package-development'] | ['dependency-audit'] |
| positive-payment-idempotent-retry | positive | PASS | ['resilience-idempotency'] | ['resilience-idempotency'] | ['messaging-patterns'] |
| explicit-resilience-idempotency-skill | explicit | PASS | ['resilience-idempotency'] | ['resilience-idempotency'] | [] |
| regression-reviewer-asks-for-idempotency | regression | PASS | ['resilience-idempotency'] | ['resilience-idempotency'] | ['messaging-patterns'] |
| boundary-broker-idempotency | boundary | PASS | ['messaging-patterns'] | ['messaging-patterns'] | ['resilience-idempotency'] |
| multi-payment-retry-testing | multi-skill | PASS | ['resilience-idempotency', 'testing-quality'] | ['resilience-idempotency', 'testing-quality'] | [] |
| negative-retry-job-interview | negative | PASS | [] | [] | [] |
