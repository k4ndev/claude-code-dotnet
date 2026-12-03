#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON=""
for candidate in python3 python; do
  # A name on PATH can be a non-working launcher (for example a Windows Store alias), so execute it.
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
    PYTHON="$candidate"
    break
  fi
done
if [[ -z "$PYTHON" ]]; then
  echo "Python 3.10+ is required for repository checks" >&2
  exit 1
fi
export PYTHON
SKIPPED=""
HAVE_DOTNET=0
if command -v dotnet >/dev/null 2>&1; then
  HAVE_DOTNET=1
elif [[ "${CCDN_REQUIRE_DOTNET:-}" == "1" ]]; then
  echo "error: CCDN_REQUIRE_DOTNET=1 but the .NET SDK (dotnet) was not found on PATH; the C# fence syntax check is mandatory" >&2
  exit 1
fi
bash "$ROOT/scripts/validate-skills.sh"
for f in "$ROOT"/scripts/*.sh; do bash -n "$f"; done
"$PYTHON" -m unittest discover -s "$ROOT/tests" -v
"$PYTHON" "$ROOT/evals/run_routing_eval.py" --backend reference
if [[ "$HAVE_DOTNET" == "1" ]]; then
  dotnet run --project "$ROOT/tools/snippet-check" -- "$ROOT/skills"
  dotnet test "$ROOT/tests/csharp-examples" --nologo
else
  echo "SKIP: .NET SDK unavailable; C# fence syntax check and compiled example tests not run (snippet-check unit tests are skipped too; set CCDN_REQUIRE_DOTNET=1 to make this a failure)" >&2
  SKIPPED="C# fence syntax check and compiled example tests (dotnet not found)"
fi
if [[ -n "$SKIPPED" ]]; then
  echo "All available repository checks passed; skipped: $SKIPPED"
else
  echo "All repository checks passed"
fi
