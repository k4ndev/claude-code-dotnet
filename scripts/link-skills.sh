#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
USAGE="Usage: link-skills.sh <project> <agent skill directory> [all|a,b,...] [--force]"
# Exit codes: 0 success (including "already installed"), 1 preflight refusal (nothing was changed),
# 2 usage error, 3 failure while linking (links created or replaced by this run are rolled back).

FORCE=0
positional=()
for arg in "$@"; do
  case "$arg" in
    --force) FORCE=1;;
    -h|--help) echo "$USAGE"; exit 0;;
    -*) echo "Unknown option $arg" >&2; echo "$USAGE" >&2; exit 2;;
    *) positional+=("$arg");;
  esac
done
if [[ ${#positional[@]} -lt 2 || ${#positional[@]} -gt 3 ]]; then
  echo "$USAGE" >&2
  exit 2
fi
PROJECT="${positional[0]}"
AGENT_DIR="${positional[1]}"
SELECT="${positional[2]:-all}"
DEST="$PROJECT/$AGENT_DIR"

# ---- Preflight: validate every name, source and target before changing the file system. ----
names=()
if [[ "$SELECT" == all ]]; then
  for skill_dir in "$ROOT"/skills/*; do
    [[ -d "$skill_dir" && -f "$skill_dir/SKILL.md" ]] || continue
    names+=("$(basename "$skill_dir")")
  done
else
  IFS=',' read -r -a requested <<< "$SELECT"
  for name in "${requested[@]}"; do
    [[ -n "$name" ]] || continue
    duplicate=0
    for seen in "${names[@]+"${names[@]}"}"; do [[ "$seen" == "$name" ]] && duplicate=1; done
    [[ $duplicate -eq 1 ]] || names+=("$name")
  done
fi

errors=0
actions=()  # "install" | "replace" | "skip", parallel to names
for name in "${names[@]+"${names[@]}"}"; do
  source="$ROOT/skills/$name"
  target="$DEST/$name"
  if [[ ! "$name" =~ ^[a-z0-9][a-z0-9-]*$ || ! -f "$source/SKILL.md" ]]; then
    echo "Unknown skill: $name" >&2
    errors=$((errors + 1)); actions+=("error"); continue
  fi
  if [[ -L "$target" ]]; then
    if [[ "$target" -ef "$source" ]]; then
      actions+=("skip")
    elif [[ $FORCE -eq 1 ]]; then
      actions+=("replace")
    else
      echo "Conflict: $target is a link to another source ($(readlink "$target")); use --force to replace the link" >&2
      errors=$((errors + 1)); actions+=("error")
    fi
  elif [[ -e "$target" ]]; then
    # Without symlink privileges (for example Git Bash on Windows) `ln -s` copies; an identical copy is
    # treated as already installed. Any other existing file or directory is never replaced, even with --force.
    if [[ -d "$target" ]] && command -v diff >/dev/null 2>&1 && diff -r -q "$source" "$target" >/dev/null 2>&1; then
      actions+=("skip")
    else
      echo "Conflict: $target already exists and is not a link to this repository; it is never replaced (move it away first)" >&2
      errors=$((errors + 1)); actions+=("error")
    fi
  else
    actions+=("install")
  fi
done
if [[ -e "$DEST" && ! -d "$DEST" ]]; then
  echo "Conflict: $DEST exists and is not a directory" >&2
  errors=$((errors + 1))
fi
if [[ $errors -gt 0 ]]; then
  echo "Preflight found $errors problem(s); nothing was installed." >&2
  exit 1
fi

# ---- Execution: not atomic. On failure, undo only what this run created or replaced. ----
created=()
replaced=()
replaced_from=()
rollback() {
  local failed="$1" count=0 i
  for target in "${created[@]+"${created[@]}"}"; do
    if [[ -L "$target" ]]; then rm -f "$target"; else rm -rf "$target"; fi
    count=$((count + 1))
  done
  for i in "${!replaced[@]}"; do
    rm -f "${replaced[$i]}"
    ln -s "${replaced_from[$i]}" "${replaced[$i]}" || echo "Could not restore ${replaced[$i]} -> ${replaced_from[$i]}" >&2
    count=$((count + 1))
  done
  echo "Installation failed while linking $failed; removed $count skill(s) installed by this run. Pre-existing files were not changed." >&2
  exit 3
}

mkdir -p "$DEST" || { echo "Installation failed: cannot create $DEST" >&2; exit 3; }
for i in "${!names[@]}"; do
  name="${names[$i]}"
  source="$ROOT/skills/$name"
  target="$DEST/$name"
  case "${actions[$i]}" in
    skip)
      echo "Already installed $name";;
    install)
      # No -f: if the target appeared after preflight, ln fails instead of replacing it.
      ln -s "$source" "$target" || rollback "$name"
      created+=("$target")
      echo "Linked $name";;
    replace)
      [[ -L "$target" ]] || rollback "$name"
      previous="$(readlink "$target")"
      if ! ln -sfn "$source" "$target"; then
        [[ -e "$target" || -L "$target" ]] || ln -s "$previous" "$target" || true
        rollback "$name"
      fi
      replaced+=("$target"); replaced_from+=("$previous")
      echo "Replaced link $name (previously $previous)";;
  esac
done
