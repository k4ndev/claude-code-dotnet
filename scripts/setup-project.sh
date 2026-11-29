#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
USAGE="Usage: setup-project.sh <project> [--agent claude|codex|cursor|copilot|opencode] [--all] [--skills a,b]"
usage() {
  cat <<EOF
$USAGE

Links skills from this repository into <project>/<agent skills directory>.

  <project>          consuming project directory (created if missing; must not start with '-', use ./-name)
  --agent NAME       claude (.claude/skills, default), codex (.agents/skills), cursor (.cursor/skills),
                     copilot (.github/skills), opencode (.opencode/skills)
  --all              link every skill (default)
  --skills a,b       link only the listed skills
  -h, --help         show this help and exit without changing anything
EOF
}
# Help wins anywhere on the command line and is handled before anything is created.
for arg in "$@"; do case "$arg" in -h|--help) usage; exit 0;; esac; done
[[ $# -ge 1 ]] || { echo "$USAGE" >&2; exit 2; }
# An option in the project position would otherwise reach `mkdir -p` as an option.
[[ "$1" != -* ]] || { echo "Unknown option $1 (the first argument must be <project>)" >&2; echo "$USAGE" >&2; exit 2; }
PROJECT="$1"; shift; AGENT=claude; SELECT=all
while [[ $# -gt 0 ]]; do case "$1" in --agent) AGENT="${2:?}"; shift 2;; --all) SELECT=all; shift;; --skills) SELECT="${2:?}"; shift 2;; *) echo "Unknown option $1" >&2; exit 2;; esac; done
case "$AGENT" in claude) DIR=.claude/skills;; codex) DIR=.agents/skills;; cursor) DIR=.cursor/skills;; copilot) DIR=.github/skills;; opencode) DIR=.opencode/skills;; *) echo "Unsupported agent $AGENT" >&2; exit 2;; esac
mkdir -p "$PROJECT"; bash "$ROOT/scripts/link-skills.sh" "$PROJECT" "$DIR" "$SELECT"
if [[ "$AGENT" == claude && ! -f "$PROJECT/CLAUDE.md" ]]; then cp "$ROOT/templates/CLAUDE.md.template" "$PROJECT/CLAUDE.md"; echo "Created CLAUDE.md template"; fi
echo "Setup complete"
