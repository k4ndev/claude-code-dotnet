# Testing and verification

## Local checks

- Bash: `bash scripts/test-all.sh`
- Windows PowerShell: `scripts\test-all.ps1`
- Python only: `python tools/validate.py`, `python -m unittest discover -s tests -v`, and `python evals/run_routing_eval.py --backend reference`
- Optional C#: `dotnet run --project tools/snippet-check -- skills` (syntax only) and `dotnet test tests/csharp-examples` (compiled, behaviour-tested critical examples)

The exact order of each runner, its optional checks and exit codes are in [SCRIPTS.md](SCRIPTS.md). A successful run ends with `All repository checks passed`, or with `All available repository checks passed; skipped: ...` naming each check that did not run; a skipped check is never reported as passed. Set `CCDN_REQUIRE_DOTNET=1` (CI does) to make a missing .NET SDK a failure instead of a SKIP.

The validator checks frontmatter, skill names/sections/examples, cross-reference links, JSON/JSONL validity, duplicate IDs, skill references, positive routing coverage, and review-fixture consistency. The unit tests include negative fixtures to prove failures are detected. C# snippet validation is syntax-only: snippets may depend on project types and are not all compiled as standalone applications. Only the critical examples listed under [Compiled C# examples](#compiled-c-examples) are compiled and executed.

Frontmatter is parsed by a dependency-free restricted grammar (`tools/ccdn/frontmatter.py`), not a full YAML parser: one `key: value` per line with a plain, single-quoted or double-quoted scalar; blank and full-line `#` comment lines are ignored. Anything else is rejected with the file and line number instead of being misread: indented or continuation lines, flow collections, block scalars (`>`, `|`), anchors/tags and other indicator characters at the start of a plain value, unbalanced or mismatched quotes, and plain values containing `: ` or ` #`. Quote such values instead.

`tests/test_regressions.py` executes `scripts/link-skills.sh` in a temporary copy (all skills, a trailing-comma selection, and an unknown skill). It needs Bash: on Windows it uses Git Bash and deliberately ignores the `System32\bash.exe` WSL launcher; if no usable Bash exists, those tests are reported as skipped, not passed. On Windows without symlink privileges Git Bash may copy directories instead of creating symlinks; the tests assert installed skills, not the link type.

`tests/test_link_preflight.py` checks the installer's preflight contract in temporary copies with an explicit destination, never `HOME`:

- a bad name after a valid one installs nothing and creates no directory;
- regular files and directories are conflicts, even with `--force`;
- one conflict blocks every other selected skill;
- a repeated install is idempotent;
- an unknown option is a usage error (exit 2);
- an `ln` failure after preflight (injected as a shell function through `BASH_ENV`) exits 3 and removes only the links created by that run.

The foreign-link `--force` test needs real symbolic links. It is skipped where Bash cannot create them, for example Git Bash without symlink rights, and runs on Linux CI.

## C# snippet check

`tools/snippet-check` parses fenced C# blocks in every Markdown file under the given directory (recursively) with the Roslyn parser bundled with the active SDK (`LanguageVersion.Latest`). A block is a backtick or `~~~` fence whose language (the first word of the info string) is `csharp`, `cs` or `c#` (any case). Each block is tried as a compilation unit, a class member and an async method body, and the context with the fewest errors is reported. Nothing is compiled, so semantic and runtime errors are not detected.

- Output: `C# syntax check passed: discovered D, parsed P, skipped S, failed 0 (syntax only; not compiled).` or `C# syntax check failed: discovered D, parsed P, skipped S, failed F; E error(s) ...`. Errors are reported as `relative/file.md:<markdown line> (snippet k): CSxxxx: <message>`.
- Exit codes: 0 pass; 1 any error, no C# block found, or every block skipped; 2 usage error.
- Skipping: put `<!-- snippet-check: skip <reason> -->` on the line directly before the fence. The reason is mandatory; a marker without a reason, a marker not directly followed by a C# fence, and an unrecognised `snippet-check` directive are errors. Skipped blocks are listed as `SKIP file:line (snippet k): reason`. An unclosed C# fence is an error.
- Current `skills/` result: discovered 43, parsed 43, skipped 0, failed 0 (checked with SDK 9.0.304). Two of the 43 are C# fences nested inside an outer Markdown example fence; they are checked too.

`tests/test_snippet_check.py` builds the checker once and runs it against temporary Markdown folders (aliases, nested and inline fences, exact Markdown error lines in all three contexts, skip markers with and without a reason, unclosed fences, no fences, usage errors) and against `skills/`. Without `dotnet` on `PATH` the module is skipped; with `CCDN_REQUIRE_DOTNET=1` it fails instead.

## Compiled C# examples

`tests/csharp-examples` is a small xUnit project that compiles the critical positive examples and checks how they behave on SQLite in-memory. SQLite is a relational provider with real transactions, constraints and triggers; the EF Core InMemory provider is deliberately not used. It verifies that:

- the outbox event carries the final, application-assigned `order.Id` and both rows are stored;
- the order and outbox inserts run in one transaction that is committed once (via command and transaction interceptors);
- a failing outbox insert, caused by a SQLite trigger, rolls back the order;
- a database-generated key is still `0` before `SaveChangesAsync`, which is why the example assigns the key itself;
- keyset paging is ordered, bounded, customer-scoped and untracked;
- the row-version mapping compiles and configures a concurrency token.

SQL Server `rowversion` behaviour is not exercised.

Drift guard: a fence preceded by `<!-- doc-snippet: path#region [path#region ...] -->` must equal the named `// <doc:region>` regions of the compiled source, joined by a blank line. `tests/test_doc_snippets.py` enforces this. It also requires the markers on the messaging and EF Core examples, and requires every source region to be documented. Changing either side alone fails the test.

## Release packaging tests

`tests/test_package_release.py` packages temporary fake project roots with `tools/package_release.py` (stdlib only). Each fake root carries a `tools/validate.py` that passes, because packaging runs the validator first. The tests cover:

- a new destination produces a validated archive with exactly the expected members;
- an existing destination is refused with a `--force` hint and stays byte-identical, and `--force` replaces it;
- injected write, publish and validation failures leave an existing destination intact or no destination at all, and no `*.tmp` files remain;
- a destination created during the build is not overwritten;
- a real second process that creates the destination after the last existence check, synchronised to run exactly at the publish call, keeps its bytes, and the run fails without leaving a `*.tmp` file;
- without `--force` publishing uses `os.link` and never `os.replace`; with `--force`, only `os.replace`;
- a failing or missing `os.link` fails closed without publishing;
- a root below a folder named `bin` is still packaged;
- build artifacts and secrets (`bin`, `obj`, `__pycache__`, `*.pyc`, `.env`, `.envrc`) are excluded, including upper- and mixed-case variants (`.GIT`, `.IDEA`, `BIN`, `Obj`, `.ENV`, `.Env.Production`, `THUMBS.DB`), while look-alikes such as `binary-notes.md` are kept;
- destinations inside the root, or that are directories, are rejected;
- paths with spaces work from the command line;
- unsafe or unplanned member names are rejected;
- the current repository packages its deliverables.

`tests/test_package_allowlist.py` copies the tracked repository into a temporary folder and adds synthetic placeholders, never real secrets: keys, certificates, `.vscode`/`.vs` data, a local report, notes, old archives, model reports and logs. It asserts that:

- the archive contains exactly the tracked deliverables;
- every tracked file is allowlisted;
- a validation failure (broken frontmatter, or an invalid `routes.json` with `--force`) leaves no new archive and keeps the previous one;
- symlinked files and directories are refused.

The symlink tests are skipped where symbolic links cannot be created.

How a release archive is verified against the release commit (member list equal to `git ls-files`, checks re-run in a clean extraction) is described in [RELEASING.md](RELEASING.md).

## Routing evaluation layers

1. Deterministic route contract: validates the reference algorithm and dataset expectations. Candidates are ranked by descending score, with ties broken by name, before the three-skill limit; `tests/test_routing_selection.py` covers more than three candidates, ties, no match and repeated-run stability.
2. LLM-based evaluation: `--backend anthropic` and `evals/run_quality_eval.py` call the Anthropic Messages API. They are paid and opt-in; see [evaluation levels and limits](../evals/README.md).
3. Real Claude Code integration: not implemented (`--backend claude-cli` reports not supported). Skill activation is model-selected, and the repository cannot claim it from deterministic test results.

`tests/test_model_adapter.py` tests the adapter offline only: scripted fake transports, a local `127.0.0.1` HTTP server (HTTP errors, `Retry-After`, timeout), malformed responses, a request budget, secret redaction, strict output parsing, scoring rules, fixture runs and the paid-call guard. These are adapter tests, not model-quality results.

## Review regression fixtures

`evals/review-fixtures/` stores a minimal changed-code fixture and an expected-output record (profile, markers, rule IDs, severities, verdict, rationale). The record is validated for internal consistency against the rulebook; it is not executed against a reviewer, so no behavioural review coverage is claimed. The validator checks known fields, the profile and rulebook flags, that IDs exist and are not deprecated, family applicability (§0 matrix and flags), one valid severity per ID, that no MAY or profile-excluded rule is expected, the SHOULD severity ceiling (after `Profile:` level/severity overrides), the `SKILLS 1.md` §7 verdict table for the worst severity, and a non-empty rationale. Reviewers still decide applicability and severity from the full references. Never accept invented IDs or treat this fixture set as a substitute for the methodology.
