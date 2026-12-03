# Scripts

- `setup-project.sh`: installs selected skills into an agent folder. Usage: `setup-project.sh <project> [--agent claude|codex|cursor|copilot|opencode] [--all] [--skills a,b] [--force]`. `-h`/`--help` anywhere prints usage to stdout and exits 0 before anything is created; missing arguments, a first argument starting with `-`, or an unknown option exit 2. `--force` is passed to `link-skills.sh`. If the linker refuses, setup stops before creating `CLAUDE.md`.
- `link-skills.sh`: `link-skills.sh <project> <agent skill directory> [all|a,b,...] [--force]` links skill directories in two phases (see below).
- `validate-skills.sh`: runs `tools/validate.py` (metadata, structure, links, routing data and review fixtures) with `$PYTHON` if set, otherwise the first of `python3`/`python` that runs and is 3.10+; exits 1 if no such Python exists or validation fails.
- `test-all.sh` and `test-all.ps1`: run all repository checks, described below. Neither builds or tests a target .NET solution.

## Skill installation (`link-skills.sh`)

1. **Preflight, before any file-system change.** It expands `all` (only folders with a `SKILL.md`) or the comma list (empty entries and duplicates are ignored). It then checks every name (`[a-z0-9][a-z0-9-]*` with an existing `skills/<name>/SKILL.md`) and every target:
   - absent: will be linked;
   - a link to this repository's skill, or (where `ln -s` copies, for example Git Bash without symlink rights) a directory identical to it: `Already installed <name>`, unchanged;
   - a link to another source or a broken link: conflict, replaced only with `--force`;
   - any regular file or directory: always a conflict, never replaced, even with `--force`.

   Any unknown name or conflict prints `Unknown skill: <name>` / `Conflict: ...`, then `Preflight found N problem(s); nothing was installed.`, and exits 1. Not even the destination directory is created.
2. **Execution.** It creates the destination, then runs `ln -s` without `-f` for new links, so a target that appeared after preflight fails instead of being replaced. With `--force` it runs `ln -sfn` for a foreign link and prints `Replaced link <name> (previously <old target>)`; the old target itself is never deleted. Execution is not atomic. If a link operation fails, it removes the links created in this run, restores replaced links, prints `Installation failed while linking <name>; removed N skill(s) installed by this run. ...` and exits 3. Pre-existing files are never touched, but a concurrent change between the phases or a failed rollback can still leave a partial state that needs manual inspection.

Exit codes: 0 success (including idempotent re-runs), 1 preflight refusal, 2 usage error (unknown option, wrong argument count), 3 execution failure. Tests run against temporary copies with explicit destination directories; `HOME` and real agent folders are never used.

## Test runners

Both runners stop at the first failing mandatory check and exit non-zero; after a failure they never print a "passed" line.

### `scripts/test-all.sh` (Bash)

Runs in this order:

1. Python discovery: the first of `python3`, `python` on `PATH` that actually runs and is 3.10+ (a non-working launcher such as a Windows Store alias is rejected). None found: `Python 3.10+ is required for repository checks`, exit 1.
2. Mandatory .NET preflight: if `CCDN_REQUIRE_DOTNET=1` and `dotnet` is not on `PATH`, prints `error: CCDN_REQUIRE_DOTNET=1 but the .NET SDK (dotnet) was not found on PATH; ...` and exits 1 before any other check.
3. `scripts/validate-skills.sh` (runs `tools/validate.py`).
4. `bash -n` on every `scripts/*.sh`.
5. `python -m unittest discover -s tests -v`.
6. `python evals/run_routing_eval.py --backend reference`.
7. `dotnet run --project tools/snippet-check -- skills` and `dotnet test tests/csharp-examples --nologo` if `dotnet` is on `PATH`; otherwise `SKIP: .NET SDK unavailable; C# fence syntax check and compiled example tests not run ...` on stderr.

It uses `set -euo pipefail`, so any failing command ends the run with a non-zero exit code.

### `scripts\test-all.ps1` (Windows PowerShell 5.1 or later)

Runs in this order (it differs from `test-all.sh`):

1. Python discovery: every `python`, then `python3` on `PATH`, then `py -3`; each is executed with a version gate and the first that is 3.10+ is used (Store aliases fail the gate). None found: throws `Python 3.10+ is required for repository checks.`. The chosen interpreter's `--version` is printed.
2. Mandatory .NET preflight: if `CCDN_REQUIRE_DOTNET=1` and `dotnet` is not on `PATH`, throws before any other check.
3. `tools\validate.py`.
4. PowerShell syntax check: every `scripts\*.ps1` is parsed with `[System.Management.Automation.Language.Parser]::ParseFile`; any parse error fails the run as `file:line: message`. The scripts are parsed, not executed.
5. `python -m unittest discover -s tests -v`.
6. `python evals\run_routing_eval.py --backend reference`.
7. `dotnet run --project tools\snippet-check -- skills` and `dotnet test tests\csharp-examples --nologo` if `dotnet` is on `PATH`; otherwise a `SKIP:` warning.
8. `bash -n` on every `scripts\*.sh` with Git Bash: `%ProgramFiles%\Git\bin\bash.exe`, `%ProgramFiles%\Git\usr\bin\bash.exe`, `%LocalAppData%\Programs\Git\bin\bash.exe`, then the first `bash` on `PATH` that is not a WSL launcher (`System32\bash.exe`, `WindowsApps\bash.exe`). None found: a `SKIP:` warning.

Every native command's exit code is checked; a failure throws, so `powershell -File scripts\test-all.ps1` exits 1.

### Final line and skipped checks

The last line of a successful run is either `All repository checks passed` or `All available repository checks passed; skipped: <checks>`, where `<checks>` lists the runner checks that did not run, separated by `; `:

- `C# fence syntax check and compiled example tests (dotnet not found)` (both runners);
- `shell script syntax check (Git Bash not found)` (`test-all.ps1` only).

Skipped unit tests are not listed there; they appear in unittest's own `OK (skipped=N)` line. Without `dotnet`, `tests/test_snippet_check.py` is skipped as a whole; without a usable Bash, the Bash-based tests in `tests/test_regressions.py` are skipped (they use their own Bash lookup).

### Optional checks and `CCDN_REQUIRE_DOTNET`

- C# fence syntax check: needs `dotnet` on `PATH` (any SDK; checked with 9.0.304 and 10.0.404). Locally a missing SDK is a reported SKIP and the run can still exit 0.
- Compiled example tests (`tests/csharp-examples`): need `dotnet` and a NuGet restore (network or a warm package cache) for EF Core SQLite and xUnit.
- Shell syntax check in `test-all.ps1`: needs Git Bash; a missing Bash is a SKIP. There is no flag that makes it mandatory.
- `CCDN_REQUIRE_DOTNET=1` (exactly `1`) makes .NET mandatory: both runners exit non-zero at the preflight, and `tests/test_snippet_check.py` fails instead of skipping. The GitHub Actions workflow sets it for both jobs.

## Release packaging

`python tools/package_release.py [--force] <destination.zip>`

- The destination must be outside the project root; otherwise it is a usage error (exit 2).
- Membership is an explicit allowlist (`RELEASE_ALLOWLIST` in `tools/package_release.py`): root documents, `VERSION`, `LICENSE`, `.gitattributes`, `.gitignore`, `.github` workflows and PR template, `docs/**/*.md`, the routing/review evaluation data and scripts, `evals/model/*.jsonl`, `scripts/*.sh|*.ps1`, `skills/*/SKILL.md|examples.md|references/*.md`, `templates/*.template`, `tests/*.py`, the C# example test project sources, and `tools` sources. Patterns are case-sensitive, and `*` never crosses `/`. Everything else is left out, for example local reports such as `RELEASE-*-REPORT.md`, notes, model reports and recorded responses. A file is not released just because Git tracks it; a test checks that every currently tracked file is covered by the allowlist.
- Deny rules win over the allowlist, matched case-insensitively. Directories: `.git`, `.idea`, `.junie`, `.vs`, `.vscode`, `__pycache__`, `.pytest_cache`, `bin`, `obj`, `node_modules`. Files: `.env`, `.env.*`, `.envrc`, `*.pyc`, `*.tmp`, `*~`, `.DS_Store`, `Thumbs.db`, keys and certificates (`*.pem`, `*.pfx`, `*.p12`, `*.key`, `*.snk`, `*.kdbx`, `id_rsa*`, `id_dsa*`, `id_ecdsa*`, `id_ed25519*`), `secrets.json`, `local.settings.json`, `*.user`, `*.suo`, `*.log`, and archives (`*.zip`, `*.7z`, `*.rar`, `*.tar`, `*.gz`, `*.tgz`).
- Symbolic links and Windows junctions fail closed. A linked directory that is not excluded, or a linked allowlisted file, or an allowlisted file that resolves outside the root, stops the run with `error: refusing to package a symbolic link ...` and exit 1; nothing is created.
- Validation gate: after planning and before the destination directory or any temporary file is created, the project's own `tools/validate.py` runs with a 300 s timeout. If it fails or is missing, the run prints `error: validation failed ...` and exits 1. No archive is created, and an existing destination stays as it was, even with `--force`. The tree is validated at that moment; edits made while packaging are not re-validated.
- An existing destination is refused with `error: destination already exists: ... (use --force to replace it)` and exit 1, and the file is left untouched. `--force` replaces it. A destination that is a directory is refused with exit 1.
- The ZIP is written to a temporary `.<name>.*.tmp` file in the destination's directory and validated before publishing: CRC check (`testzip`), member list equal to the planned file list, no duplicates, no absolute, drive, `..` or backslash names, every member under `<project-folder>/`. On any failure the destination is left as it was (or absent).
- Temporary file cleanup: the temporary name is deleted in a `finally` block after success and after every failure. Deletion is best effort: if it fails (for example a scanner or another process holds the file open), the error is ignored and a `.<name>.*.tmp` file can remain in the destination's directory. It is never the published destination name and is safe to delete.
- Publishing without `--force` is an atomic create-if-absent: the validated temporary file is hard-linked to the destination name with `os.link`, which fails if that name already exists, and the temporary name is then removed. A destination created by another process at any time before the link, including after the last existence check, is never replaced: the run fails with `error: destination was created by someone else before publishing and was left unchanged: ...` and exit 1. `os.replace` is used only with `--force`.
- Portability: the no-replace publish needs hard-link support in the destination directory (for example NTFS, ext4, XFS, Btrfs, APFS). Where hard links are unavailable (for example FAT32/exFAT, some network shares, or a Python without `os.link`) the run fails closed with `error: atomic no-replace publish failed: ...` and exit 1, nothing is published and the temporary file is deleted (best effort, as above); choose another destination or use `--force`, which accepts replace semantics. After a successful link a leftover temporary name is a second hard link to the published ZIP.
- With `--force` the destination is replaced atomically by `os.replace`; a concurrently created destination is replaced as well. On Windows `os.replace` can fail while another process has the destination open; the run then exits 1, the existing file is kept and the temporary file is deleted (best effort, as above).
- Success prints `Created <destination> (<bytes> bytes, <n> files, sha256 <hex>)` and exits 0.
