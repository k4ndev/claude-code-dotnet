# Releasing

## Versioning

Releases use `MAJOR.MINOR.PATCH`. The version is written in exactly four places, which must agree:

- `VERSION`
- `README.md` (the `**Version X.Y.Z**` line)
- `tools/ccdn/__init__.py` (`__version__`)
- the newest `CHANGELOG.md` heading (`## X.Y.Z — YYYY-MM-DD`)

No script, workflow or test embeds the version. The archive name `claude-code-dotnet-vX.Y.Z.zip` is chosen by whoever runs the packager. The tag is `vX.Y.Z`.

## Release checklist

1. **Version and notes.** Update the four version references. Add a CHANGELOG section that lists only the changes actually made. Do not rewrite earlier entries, except to correct a demonstrably false claim; mark that kind of correction as such. `git grep -n "<previous version>"` must then match only historical CHANGELOG lines.
2. **Checks, with .NET mandatory.** Both runners must end with `All repository checks passed`. A `skipped:` final line is not a pass for a release.
   - Windows PowerShell: `$env:CCDN_REQUIRE_DOTNET = '1'; .\scripts\test-all.ps1`
   - Bash: `CCDN_REQUIRE_DOTNET=1 bash scripts/test-all.sh`
3. **Commit review.** Run `git status`, `git diff --check`, `git diff` and `git diff --cached`. Confirm that no secrets, dumps, personal paths, caches or archives are staged (`.gitignore` excludes the usual ones), then commit.
4. **Package from a clean checkout of the release commit.** Use a clone, not the working copy, so untracked or ignored local files cannot enter the archive. The clone's folder name becomes the archive root, so it must be `claude-code-dotnet`. The destination must be outside the clone.

   ```bash
   git clone <repository> <scratch>/claude-code-dotnet
   git -C <scratch>/claude-code-dotnet checkout <release-commit>
   python <scratch>/claude-code-dotnet/tools/package_release.py <out>/claude-code-dotnet-vX.Y.Z.zip
   ```

   Without `--force` the packager never replaces an existing file, so never use `--force` on an archive that has been published. A corrected build gets a new version.
5. **Verify the archive.**
   - From the clone, the member list must equal `git ls-files`:

     ```bash
     python -c "import subprocess,sys,zipfile; z={n.split('/',1)[1] for n in zipfile.ZipFile(sys.argv[1]).namelist()}; g=set(subprocess.run(['git','ls-files','-z'],capture_output=True,check=True).stdout.decode().split(chr(0)))-{''}; print('missing',sorted(g-z)); print('extra',sorted(z-g)); sys.exit(z!=g)" <out>/claude-code-dotnet-vX.Y.Z.zip
     ```

   - Extract the archive into an empty folder and run both runners there with `CCDN_REQUIRE_DOTNET=1`.
   - Record the archive's size, member count and SHA-256 (`Get-FileHash -Algorithm SHA256` or `sha256sum`).
6. **Tag.** `git tag -a vX.Y.Z -m "Release vX.Y.Z" <release-commit>`. Check `git rev-parse "vX.Y.Z^{commit}"` against the release commit. Never move an existing tag that points to a different commit.
7. **Push.** Use a normal, non-force push: `git push origin <branch>`, then `git push origin vX.Y.Z`.
8. **CI.** Wait until both jobs of the "Validate toolkit" workflow (`ubuntu-latest` and `windows-latest`) pass for the release commit. A workflow file alone is not evidence.
9. **GitHub Release.** Create it from the tag. Use the CHANGELOG section as the notes, attach the verified archive and state its SHA-256.

## Limitations

- Archives are not byte-reproducible. ZIP entries carry the checkout's file timestamps, and archives built on different operating systems differ, so a SHA-256 identifies one specific build. Compare content with the member list and per-file hashes.
- Publishing without `--force` needs hard-link support in the destination directory; see [SCRIPTS.md](SCRIPTS.md#release-packaging).
