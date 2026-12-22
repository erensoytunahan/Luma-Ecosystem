#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MOD_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
MOD_NAME="$(basename "$MOD_DIR")"

is_owned_symlink() {
  local dst="$1"
  [ -L "$dst" ] || return 1
  local target
  target="$(readlink "$dst")"
  case "$target" in
    "$MOD_DIR"/*|"$MOD_DIR") return 0 ;;
    *) return 1 ;;
  esac
}

safe_link() {
  local src="$1"
  local dst="$2"
  mkdir -p "$(dirname "$dst")"
  if is_owned_symlink "$dst"; then
    rm -f "$dst"
  elif [ -e "$dst" ] || [ -L "$dst" ]; then
    echo "  [skip] $dst already exists and is not managed by $MOD_NAME"
    return 0
  fi
  ln -s "$src" "$dst"
  echo "  [linked] $dst -> $src"
}

safe_remove() {
  local dst="$1"
  if is_owned_symlink "$dst"; then
    rm -f "$dst"
    echo "  [removed] $dst"
  elif [ -e "$dst" ] || [ -L "$dst" ]; then
    echo "  [skip] $dst is not managed by $MOD_NAME"
  fi
}

STATE_DIR="$HOME/.luma-life"

if [[ "${1:-}" == "--uninstall" ]]; then
  safe_remove "$HOME/.gemini/config/plugins/$MOD_NAME"
  for d in "$MOD_DIR"/skills/*; do
    [ -d "$d" ] || continue
    safe_remove "$HOME/.codex/skills/$(basename "$d")"
    safe_remove "$HOME/.agents/skills/$(basename "$d")"
  done
  if [ -f "$STATE_DIR/cli_path" ] && [ "$(cat "$STATE_DIR/cli_path")" = "$MOD_DIR/scripts/luma_life.py" ]; then
    rm -f "$STATE_DIR/cli_path"
  fi
  echo "[OK] Removed $MOD_NAME"
  exit 0
fi

safe_link "$MOD_DIR" "$HOME/.gemini/config/plugins/$MOD_NAME"
for d in "$MOD_DIR"/skills/*; do
  [ -d "$d" ] || continue
  safe_link "$d" "$HOME/.codex/skills/$(basename "$d")"
  safe_link "$d" "$HOME/.agents/skills/$(basename "$d")"
done
mkdir -p "$STATE_DIR"
printf '%s\n' "$MOD_DIR/scripts/luma_life.py" > "$STATE_DIR/cli_path"
echo "[OK] Installed $MOD_NAME for Antigravity and Codex"
