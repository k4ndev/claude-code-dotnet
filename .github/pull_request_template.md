## Summary

<!-- What changes and why. -->

## Checks run

<!-- Paste each exact command and its final line. Mark anything that was not run as NOT RUN and say why. -->

- [ ] `scripts\test-all.ps1` (Windows PowerShell), with `CCDN_REQUIRE_DOTNET=1` if a .NET SDK is installed
- [ ] `bash scripts/test-all.sh`, with `CCDN_REQUIRE_DOTNET=1` if a .NET SDK is installed

## Checklist

- [ ] `CHANGELOG.md` describes user-visible changes.
- [ ] Routing cases in `evals/routing-cases.jsonl` are added or updated when a skill's description or ownership changes.
- [ ] `skills/dotnet-code-review/references/` is unchanged, or the change was explicitly approved by the maintainers.
- [ ] No secrets, dumps, personal data, local paths, caches or release archives are included.
