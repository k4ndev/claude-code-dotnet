# Design Principles

- Correctness before cleverness; prefer simple maintainable code.
- Inspect repository target frameworks, analyzers, dependencies, and conventions first.
- Respect the existing architecture; do not force Clean Architecture, CQRS, or interfaces without a reason.
- Treat async cancellation, task ownership, and resource lifetime as end-to-end concerns.
- Enforce security at trust boundaries and on the server.
- Measure performance before optimizing.
- Test behavior deterministically at the right level.
- Keep diffs focused and public contracts stable.
- Separate observed facts, assumptions, and recommendations; never fabricate test/build results.
