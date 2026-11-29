#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT="${1:?project path required}"
AGENT_DIR="${2:?agent skill directory required}"
SELECT="${3:-all}"
DEST="$PROJECT/$AGENT_DIR"
mkdir -p "$DEST"

link_one() {
  # Separate declarations: bash expands every word of a single `local` command
  # before assigning any of them, so `local n=... s=.../$n` fails under `set -u`.
  local name="$1"
  local source="$ROOT/skills/$name"
  local target="$DEST/$name"
  if [[ ! -f "$source/SKILL.md" ]]; then
    echo "Unknown skill: $name" >&2
    return 1
  fi
  if [[ -e "$target" && ! -L "$target" ]]; then
    echo "Skipping existing directory: $target"
    return 0
  fi
  ln -sfn "$source" "$target"
  echo "Linked $name"
}

if [[ "$SELECT" == all ]]; then
  for skill_dir in "$ROOT"/skills/*; do
    [[ -d "$skill_dir" ]] || continue
    [[ -f "$skill_dir/SKILL.md" ]] || continue
    link_one "$(basename "$skill_dir")"
  done
else
  IFS=',' read -r -a names <<< "$SELECT"
  for name in "${names[@]}"; do
    [[ -n "$name" ]] || continue
    link_one "$name"
  done
fi
