#!/usr/bin/env bash

# Link the instructions and skills maintained here into installed agent homes.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
instructions_file="${repo_root}/global/AGENTS.md"

if [[ ! -s "$instructions_file" ]]; then
  echo "Missing or empty instructions file: $instructions_file" >&2
  exit 1
fi

skills=()
for skill_file in "${repo_root}"/*/SKILL.md; do
  [[ -f "$skill_file" ]] || continue
  skill_dir="${skill_file%/SKILL.md}"
  skills+=("${skill_dir##*/}")
done

if (( ${#skills[@]} == 0 )); then
  echo "No top-level skill directories containing SKILL.md found in $repo_root" >&2
  exit 1
fi

skill_homes=(
  "${HOME}/.agents/skills"
)

if [[ -d "${HOME}/.claude" ]]; then
  skill_homes+=("${HOME}/.claude/skills")
fi

check_only=false
if [[ "${1:-}" == "--check" ]]; then
  check_only=true
elif [[ $# -gt 0 ]]; then
  echo "Usage: $(basename "$0") [--check]" >&2
  exit 2
fi

failures=0

sync_link() {
  local source_path="$1"
  local destination="$2"

  if [[ -L "$destination" ]] && [[ "$destination" -ef "$source_path" ]]; then
    echo "OK       $destination"
  elif [[ -L "$destination" ]]; then
    if [[ "$check_only" == true ]]; then
      echo "STALE    $destination" >&2
      failures=1
    else
      rm "$destination"
      ln -s "$source_path" "$destination"
      echo "UPDATED  $destination"
    fi
  elif [[ -e "$destination" ]]; then
    # An empty placeholder or an identical copy can be replaced without data loss.
    if [[ -f "$destination" ]] && { [[ ! -s "$destination" ]] || cmp -s "$source_path" "$destination"; }; then
      if [[ "$check_only" == true ]]; then
        echo "UNLINKED $destination" >&2
        failures=1
      else
        rm "$destination"
        ln -s "$source_path" "$destination"
        echo "MIGRATED $destination"
      fi
    else
      echo "REFUSED  $destination exists and is not a matching file or symlink" >&2
      failures=1
    fi
  elif [[ "$check_only" == true ]]; then
    echo "MISSING  $destination" >&2
    failures=1
  else
    ln -s "$source_path" "$destination"
    echo "LINKED   $destination"
  fi
}

if [[ -d "${HOME}/.claude" ]]; then
  sync_link "$instructions_file" "${HOME}/.claude/CLAUDE.md"
fi

if [[ -d "${HOME}/.codex" ]]; then
  sync_link "$instructions_file" "${HOME}/.codex/AGENTS.md"
fi

for skill_home in "${skill_homes[@]}"; do
  if [[ "$check_only" == false ]]; then
    mkdir -p "$skill_home"
  fi

  for skill in "${skills[@]}"; do
    source_path="${repo_root}/${skill}"
    destination="${skill_home}/${skill}"
    sync_link "$source_path" "$destination"
  done
done

exit "$failures"
