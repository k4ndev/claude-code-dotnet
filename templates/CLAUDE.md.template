# Project Instructions

- Project: <PROJECT_NAME>
- Purpose: <PROJECT_PURPOSE>
- Target framework(s): <TARGET_FRAMEWORKS>
- Profile: <WebApi|MinimalApi|Worker|Library|Console|UI|Legacy>
- Markers: <EFCore, Oracle, Messaging, gRPC, Container>

Before changing code, inspect the solution, project instructions, target frameworks, analyzers, architecture, callers, tests, and configuration. Follow local conventions and make focused changes. Use async APIs and propagate cancellation appropriately. Validate inputs at trust boundaries and authorize resources server-side. Keep secrets/PII out of source and logs. Add tests for changed behavior.

For review requests, use `dotnet-code-review` and load both references. Do not invent Rule IDs. If a reference is unavailable, state that review is limited to general engineering concerns. Report exact build/test commands and results; never claim checks ran when they did not.

## Skill routing and coordination

- Start with the narrowest skill whose purpose and activation conditions match the requested deliverable. A keyword alone is not a reason to activate a skill.
- Use multiple skills only when the prompt contains distinct responsibilities (for example, EF Core query semantics plus measured performance); assign each skill one deliverable and consolidate overlapping findings once.
- `dotnet-code-review` coordinates complete diff reviews. Add a specialist only for material domain semantics; do not emit duplicate findings.
- Respect explicit user scope and skill requests. If no skill clearly owns the task, answer normally or ask a focused question.
- The repository's routing JSON is a maintainer test contract, not a Claude Code priority engine. Do not claim deterministic tests prove model selection.
