# Testing and verification

## Local checks

- Bash: `bash scripts/test-all.sh`
- Windows PowerShell: `scripts\test-all.ps1`
- Python only: `python tools/validate.py`, `python -m unittest discover -s tests -v`, and `python evals/run_routing_eval.py --backend reference`
- Optional C# snippets: `dotnet run --project tools/snippet-check -- skills`

The exact order of each runner, its optional checks and exit codes are in [SCRIPTS.md](SCRIPTS.md). A successful run ends with `All repository checks passed`, or with `All available repository checks passed; skipped: ...` naming each check that did not run; a skipped check is never reported as passed. Set `CCDN_REQUIRE_DOTNET=1` (CI does) to make a missing .NET SDK a failure instead of a SKIP.

The validator checks frontmatter, skill names/sections/examples, cross-reference links, JSON/JSONL validity, duplicate IDs, skill references, positive routing coverage, and review-fixture consistency. The unit tests include negative fixtures to prove failures are detected. C# snippet validation is syntax-only: snippets may depend on project types and are not all compiled as standalone applications.

Frontmatter is parsed by a dependency-free restricted grammar (`tools/ccdn/frontmatter.py`), not a full YAML parser: one `key: value` per line with a plain, single-quoted or double-quoted scalar; blank and full-line `#` comment lines are ignored. Anything else is rejected with the file and line number instead of being misread: indented or continuation lines, flow collections, block scalars (`>`, `|`), anchors/tags and other indicator characters at the start of a plain value, unbalanced or mismatched quotes, and plain values containing `: ` or ` #`. Quote such values instead.

`tests/test_regressions.py` executes `scripts/link-skills.sh` in a temporary copy (all skills, a trailing-comma selection, and an unknown skill). It needs Bash: on Windows it uses Git Bash and deliberately ignores the `System32\bash.exe` WSL launcher; if no usable Bash exists, those tests are reported as skipped, not passed. On Windows without symlink privileges Git Bash may copy directories instead of creating symlinks; the tests assert installed skills, not the link type.

## C# snippet check

`tools/snippet-check` parses fenced C# blocks in every Markdown file under the given directory (recursively) with the Roslyn parser bundled with the active SDK (`LanguageVersion.Latest`). A block is a backtick or `~~~` fence whose language (the first word of the info string) is `csharp`, `cs` or `c#` (any case). Each block is tried as a compilation unit, a class member and an async method body, and the context with the fewest errors is reported. Nothing is compiled, so semantic and runtime errors are not detected.

- Output: `C# syntax check passed: discovered D, parsed P, skipped S, failed 0 (syntax only; not compiled).` or `C# syntax check failed: discovered D, parsed P, skipped S, failed F; E error(s) ...`. Errors are reported as `relative/file.md:<markdown line> (snippet k): CSxxxx: <message>`.
- Exit codes: 0 pass; 1 any error, no C# block found, or every block skipped; 2 usage error.
- Skipping: put `<!-- snippet-check: skip <reason> -->` on the line directly before the fence. The reason is mandatory; a marker without a reason, a marker not directly followed by a C# fence, and an unrecognised `snippet-check` directive are errors. Skipped blocks are listed as `SKIP file:line (snippet k): reason`. An unclosed C# fence is an error.
- Current `skills/` result: discovered 40, parsed 40, skipped 0, failed 0 (checked with SDK 9.0.304 and 10.0.404). Two of the 40 are C# fences nested inside an outer Markdown example fence; they are checked too.

`tests/test_snippet_check.py` builds the checker once and runs it against temporary Markdown folders (aliases, nested and inline fences, exact Markdown error lines in all three contexts, skip markers with and without a reason, unclosed fences, no fences, usage errors) and against `skills/`. Without `dotnet` on `PATH` the module is skipped; with `CCDN_REQUIRE_DOTNET=1` it fails instead.

## Release packaging tests

`tests/test_package_release.py` packages temporary fake project roots with `tools/package_release.py` (stdlib only): a new destination produces a validated archive with exactly the expected members; an existing destination is refused with a `--force` hint and stays byte-identical; `--force` replaces it; injected write, publish and validation failures leave an existing destination intact or no destination at all, and no `*.tmp` files remain; a destination created during the build is not overwritten; a real second process that creates the destination after the last existence check, synchronised to run exactly at the publish call, keeps its bytes and the run fails without leaving a `*.tmp` file; without `--force` publishing uses `os.link` and never `os.replace`, with `--force` only `os.replace`; a failing or missing `os.link` fails closed without publishing; a root below a folder named `bin` is still packaged; build artifacts and secrets (`bin`, `obj`, `__pycache__`, `*.pyc`, `.env`) are excluded, including upper- and mixed-case variants (`.GIT`, `.IDEA`, `BIN`, `Obj`, `.ENV`, `.Env.Production`, `THUMBS.DB`), while look-alikes such as `.envrc` and `binary-notes.md` are kept; destinations inside the root or that are directories are rejected; paths with spaces work from the command line; unsafe or unplanned member names are rejected; and the current repository packages its deliverables.

How a release archive is verified against the release commit (member list equal to `git ls-files`, checks re-run in a clean extraction) is described in [RELEASING.md](RELEASING.md).

## Routing evaluation layers

1. Deterministic route contract: validates the reference algorithm and dataset expectations.
2. LLM-based evaluation: future adapter should use identical cases and record provider/model/configuration.
3. Real Claude Code integration: not currently implemented; skill activation is model-selected and the repository cannot claim it from deterministic test results.

## Review regression fixtures

`evals/review-fixtures/` stores a minimal changed-code fixture and an expected-output record (profile, markers, rule IDs, severities, verdict, rationale). The record is validated for internal consistency against the rulebook; it is not executed against a reviewer, so no behavioural review coverage is claimed. The validator checks known fields, the profile and rulebook flags, that IDs exist and are not deprecated, family applicability (§0 matrix and flags), one valid severity per ID, that no MAY or profile-excluded rule is expected, the SHOULD severity ceiling (after `Profile:` level/severity overrides), the `SKILLS 1.md` §7 verdict table for the worst severity, and a non-empty rationale. Reviewers still decide applicability and severity from the full references. Never accept invented IDs or treat this fixture set as a substitute for the methodology.
