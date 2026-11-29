# Safe Workflows

## Review
Inspect scope and diff; determine profile/markers; load required guideline; trace callers, data flow, DI, config, transactions, and tests; validate evidence and exceptions; deduplicate; report locations and uncertainty; do not edit during review.

## Implement
Clarify behavior; inspect local patterns; identify validation/auth/persistence/failure semantics; make a minimal cohesive change; add tests; run targeted build/tests; inspect final diff and secrets.

## Database change
Inspect provider and migrations; consider locks, table size, backfill, compatibility, rollback; do not run against shared/production DB without explicit authorization.

## Dependency change
Check vulnerability, license, support, transitive impact, breaking changes, and target compatibility; avoid floating versions; run restore/build/tests.
