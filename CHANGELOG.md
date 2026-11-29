# Changelog

## 0.2.1 — 2026-11-26
Fixes for nine independently audited findings (7 confirmed, 2 partially confirmed, none rejected). The supplied `references/guidline.en.md` and `references/SKILLS 1.md` are unchanged; rulebook discrepancies are documented in the skills instead.
- `security-audit` example: `FindAsync(invoiceId, cancellationToken)` bound to the `params object[]` overload with two key values and threw instead of demonstrating the missing ownership check; it now passes the key as an array and remains deliberately insecure.
- `messaging-patterns` outbox example: removed the redundant manual `BeginTransactionAsync`/`CommitAsync` around a single atomic `SaveChangesAsync` (partially confirmed: it only fails under a retrying execution strategy such as `EnableRetryOnFailure`); multi-step transactions must run inside `Database.CreateExecutionStrategy().ExecuteAsync(...)`.
- `dependency-audit`: the vulnerable and outdated checks now use `--include-transitive` as separate commands, and mention `NuGetAuditMode=all`. Documented that the rulebook's TECH-07 combined `--vulnerable --outdated` form is rejected by the CLI.
- Reference router: negated mentions ("do not use X", "don't", "never", "avoid", "without", "not") no longer activate a skill through either the explicit branch or scoring. Negated lists ("not X or Y") remain out of scope. The routing contract now has 103 cases.
- Review fixture validation (partially confirmed: no reviewer/LLM backend exists, so this is deterministic consistency checking only): the guideline parser exposes each rule's level, default severity and profile override; the validator checks `severities` (length, allowed values), the SHOULD·Low ceiling, MAY rules, verdict consistency with the methodology table, string `markers` and a non-empty `rationale`. Fixture docs no longer imply behavioural review coverage.
- `dotnet-code-review`: documented that API-12 targets the MVC model-binding pipeline and that Minimal API source attributes (`[FromRoute]`, `[FromQuery]`, `[FromHeader]`, `[FromBody]`, `[FromServices]`, `[AsParameters]`) are not a finding by themselves; documented the `SKILLS.md` → `references/SKILLS 1.md` alias and that historical `archive/` versions are not shipped.
- Frontmatter parser: enforces the restricted single-line `key: value` grammar and rejects flow/block/anchor/tag syntax, unbalanced quotes, continuation lines and unquoted `: `/` #` with line-specific errors (latent: no shipped skill was affected).
- `setup-project.sh`: `--help`/`-h` anywhere prints usage to stdout and exits 0 without side effects (previously `--help` became the project path and ran `mkdir -p --help`); an option as the first argument now exits 2 without creating anything.
- Added regression tests for every fix (59 unit tests).

## 0.2.0 — 2026-11-25
- Expanded all 18 original skills with structured activation rules, workflows, examples, edge cases, and routing scenarios.
- Added `dotnet-diagnostics` and `nuget-package-development` for independent runtime-evidence and first-party library responsibilities.
- Added a 100-case deterministic routing contract, reference router, reports, Python validation/unit tests, and C# snippet syntax checks.
- Added skill routing/architecture/quality documentation, cross-platform scripts, CI, version metadata, and ZIP release tooling.
- Fixed `link-skills.sh`: in 0.1.0 the default `all` mode aborted on the first skill (`n: unbound variable`, because a single `local n=... s=.../$n` expands `$n` before assigning it under `set -u`), so `setup-project.sh` without `--skills` never installed anything. Also fixed a failing exit status when a non-skill directory sorted last or the `--skills` list had a trailing comma. Regression tests now run on Linux and on Windows with Git Bash.
- Scripts are invoked through `bash` (no reliance on the executable bit), and Bash/PowerShell runners only accept a Python that actually starts and is 3.10+.
- Documented that deterministic routing tests do not establish actual Claude Code model activation.
- Added the supported .NET versions matrix to the README and documented the TECH-01 C# 13/.NET 10 C# 14 discrepancy in the code-review skill.

## 0.1.0
- Initial 18-skill .NET Agent Skills scaffold.
- Preserved supplied review methodology and guideline.
- Added setup, linking, validation scripts, and documentation.
