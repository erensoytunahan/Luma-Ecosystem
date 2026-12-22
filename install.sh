#!/usr/bin/env bash
set -euo pipefail
umask 077

# Luma Ecosystem — macOS / Linux Installer
# Supports Antigravity, Codex, Claude Code, Cursor, Windsurf, and automatic detection.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODULES=("luma-web" "luma-desk" "luma-build" "luma-life")
if [[ "${1:-}" == "--core" ]]; then
  shift
  exec python3 "$ROOT_DIR/luma-core/install.py" "$@"
fi
UNINSTALL=false
TARGETS=()

usage() {
  cat <<'EOF'
Usage: bash install.sh [OPTIONS] [TARGETS...]

Targets:
  auto          Detect installed AI tools automatically (default)
  antigravity   Link plugins into ~/.gemini/config/plugins/
  codex         Link skills into ~/.agents/skills/
  claude        Link skills into ~/.claude/skills/
  cursor        Install managed rule into ~/.cursor/rules/luma-ecosystem.mdc
  windsurf      Link skills into ~/.codeium/windsurf/skills/
  all           Install for all supported AI tools

Options:
  --uninstall   Remove Luma Ecosystem symlinks and managed files
  -h, --help    Show this help message
EOF
}

for arg in "$@"; do
  case "$arg" in
    --uninstall) UNINSTALL=true ;;
    -h|--help) usage; exit 0 ;;
    auto|antigravity|codex|claude|cursor|windsurf|all) TARGETS+=("$arg") ;;
    *)
      echo "Unknown argument: $arg" >&2
      usage
      exit 1
      ;;
  esac
done

if [ ${#TARGETS[@]} -eq 0 ]; then
  if [ "$UNINSTALL" = true ]; then
    TARGETS=("all")
  else
    TARGETS=("auto")
  fi
fi

is_owned_symlink() {
  local dst="$1"
  [ -L "$dst" ] || return 1
  local target
  target="$(readlink "$dst")"
  case "$target" in
    "$ROOT_DIR"/*|"$ROOT_DIR") return 0 ;;
    *) return 1 ;;
  esac
}

link_item() {
  local src="$1"
  local dst="$2"
  if [ "$UNINSTALL" = true ]; then
    if is_owned_symlink "$dst"; then
      rm -f "$dst"
      echo "  [removed] $dst"
    elif [ -e "$dst" ] || [ -L "$dst" ]; then
      echo "  [skip] $dst is not managed by this Luma Ecosystem folder"
    fi
  else
    mkdir -p "$(dirname "$dst")"
    if is_owned_symlink "$dst"; then
      rm -f "$dst"
    elif [ -e "$dst" ] || [ -L "$dst" ]; then
      echo "  [skip] $dst already exists and is not managed by Luma Ecosystem"
      return 0
    fi
    ln -s "$src" "$dst"
    echo "  [linked]  $dst -> $src"
  fi
}

link_skills_into() {
  local dest_dir="$1"
  for mod in "${MODULES[@]}"; do
    for skill_dir in "$ROOT_DIR/$mod"/skills/*; do
      [ -d "$skill_dir" ] || continue
      local skill_name
      skill_name="$(basename "$skill_dir")"
      link_item "$skill_dir" "$dest_dir/$skill_name"
    done
  done
}

install_antigravity() {
  echo "==> Antigravity"
  for mod in "${MODULES[@]}"; do
    link_item "$ROOT_DIR/$mod" "$HOME/.gemini/config/plugins/$mod"
  done
}

install_codex() {
  echo "==> Codex"
  for mod in "${MODULES[@]}"; do
    for skill_dir in "$ROOT_DIR/$mod"/skills/*; do
      [ -d "$skill_dir" ] || continue
      local skill_name
      skill_name="$(basename "$skill_dir")"
      # Retire duplicate links from older installs of this same package.
      local legacy="$HOME/.codex/skills/$skill_name"
      if [ -L "$legacy" ] && [ "$(readlink "$legacy")" = "$skill_dir" ]; then
        rm -f "$legacy"
      fi
      link_item "$skill_dir" "$HOME/.agents/skills/$skill_name"
    done
  done
  for skill_name in define-goal cli-creator security-best-practices; do
    skill_dir="$ROOT_DIR/github/skills/$skill_name"
    if [ -f "$skill_dir/SKILL.md" ] || [ "$UNINSTALL" = true ]; then
      link_item "$skill_dir" "$HOME/.agents/skills/$skill_name"
    fi
  done
}

install_claude() {
  echo "==> Claude Code"
  link_skills_into "$HOME/.claude/skills"
}

install_windsurf() {
  echo "==> Windsurf"
  link_skills_into "$HOME/.codeium/windsurf/skills"
}

install_cursor() {
  echo "==> Cursor"
  local rule_file="$HOME/.cursor/rules/luma-ecosystem.mdc"
  local marker="# luma-managed: $ROOT_DIR"
  if [ "$UNINSTALL" = true ]; then
    if [ -f "$rule_file" ] && grep -Fq "$marker" "$rule_file"; then
      rm -f "$rule_file"
      echo "  [removed] $rule_file"
    elif [ -e "$rule_file" ]; then
      echo "  [skip] $rule_file is not managed by this Luma Ecosystem folder"
    fi
    return 0
  fi

  mkdir -p "$(dirname "$rule_file")"
  if [ -f "$rule_file" ] && ! grep -Fq "$marker" "$rule_file"; then
    echo "  [skip] $rule_file already exists and is not managed by Luma Ecosystem"
    return 0
  fi
  cat > "$rule_file" <<EOF
---
description: Luma Ecosystem adaptive local assistant rules
alwaysApply: true
---
$marker
When ~/.luma-life/profile.json exists, read it first and adapt language, explanation depth (beginner/learner/pro), domain terminology, and learned preferences.
Keep personal notes, tasks, and custom upgrades inside ~/.luma-life/.
Skills are located under: $ROOT_DIR/{luma-web,luma-desk,luma-build,luma-life}/skills/
Always ask before destructive actions, cite sources for web claims, and run a test before claiming code work done.
EOF
  echo "  [written] $rule_file"
}

resolve_auto_targets() {
  local detected=()
  [ -d "$HOME/.gemini" ] && detected+=("antigravity")
  ([ -d "$HOME/.codex" ] || [ -d "$HOME/.agents" ]) && detected+=("codex")
  [ -d "$HOME/.claude" ] && detected+=("claude")
  [ -d "$HOME/.cursor" ] && detected+=("cursor")
  [ -d "$HOME/.codeium/windsurf" ] && detected+=("windsurf")
  if [ ${#detected[@]} -eq 0 ]; then
    detected=("antigravity" "codex")
  fi
  echo "==> Auto-detected AI tools: ${detected[*]}"
  printf '%s\n' "${detected[@]}"
}

EXPANDED_TARGETS=()
for target in "${TARGETS[@]}"; do
  case "$target" in
    auto)
      while IFS= read -r det; do
        [ -n "$det" ] && EXPANDED_TARGETS+=("$det")
      done < <(resolve_auto_targets)
      ;;
    all)
      EXPANDED_TARGETS+=("antigravity" "codex" "claude" "cursor" "windsurf")
      ;;
    *)
      EXPANDED_TARGETS+=("$target")
      ;;
  esac
done

for target in "${EXPANDED_TARGETS[@]}"; do
  case "$target" in
    antigravity) install_antigravity ;;
    codex) install_codex ;;
    claude) install_claude ;;
    cursor) install_cursor ;;
    windsurf) install_windsurf ;;
  esac
done

STATE_DIR="$HOME/.luma-life"
# Shared utilities stay available while any platform is linked.
if [ "$UNINSTALL" = true ]; then
  for item in \
    "$HOME"/.agents/skills/luma-* \
    "$HOME"/.gemini/config/plugins/luma-* \
    "$HOME"/.claude/skills/luma-* \
    "$HOME"/.codeium/windsurf/skills/luma-*; do
    if is_owned_symlink "$item"; then
      echo "[OK] Other Luma links still active. Keeping CLI."
      exit 0
    fi
  done
fi
link_item "$ROOT_DIR/luma-build/scripts/luma-suite" "$STATE_DIR/bin/luma-suite"
link_item "$ROOT_DIR/luma-build/scripts/suite.py" "$STATE_DIR/bin/suite.py"
link_item "$ROOT_DIR/luma-life/scripts/luma_life.py" "$STATE_DIR/bin/luma-life"
link_item "$ROOT_DIR/luma-life/scripts/luma_mcp.py" "$STATE_DIR/bin/luma-mcp"
link_item "$ROOT_DIR/luma-build/scripts/luma_gate.py" "$STATE_DIR/bin/luma-gate"
link_item "$ROOT_DIR/luma-desk/scripts/luma_files.py" "$STATE_DIR/bin/luma-files"
link_item "$ROOT_DIR/luma_update.py" "$STATE_DIR/bin/luma-update"
if [ "$UNINSTALL" = true ]; then
  if [ -f "$STATE_DIR/cli_path" ] && [ "$(cat "$STATE_DIR/cli_path")" = "$ROOT_DIR/luma-life/scripts/luma_life.py" ]; then
    rm -f "$STATE_DIR/cli_path"
  fi
  if [ -f "$STATE_DIR/files_cli_path" ] && [ "$(cat "$STATE_DIR/files_cli_path")" = "$ROOT_DIR/luma-desk/scripts/luma_files.py" ]; then
    rm -f "$STATE_DIR/files_cli_path"
  fi
  echo ""
  echo "[OK] Luma Ecosystem removed."
else
  mkdir -p "$STATE_DIR"
  printf '%s\n' "$ROOT_DIR/luma-life/scripts/luma_life.py" > "$STATE_DIR/cli_path"
  printf '%s\n' "$ROOT_DIR/luma-desk/scripts/luma_files.py" > "$STATE_DIR/files_cli_path"
  echo ""
  echo "[OK] Luma Ecosystem installed."
  echo "Run 'python3 \"$ROOT_DIR/doctor.py\"' to verify your setup."
fi
