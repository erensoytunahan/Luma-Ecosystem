#!/usr/bin/env python3
"""Luma Ecosystem — Cross-platform health check and test runner (macOS, Linux, Windows)."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODULES = ("luma-web", "luma-desk", "luma-build", "luma-life")
ORIGIN_TEXT = (
    "way_of_avci\n"
    "Made by avci (avcomr), alongside Orbit.\n"
    "A gift for all beloved users.\n"
    "avci was here."
)


def check_module(name: str) -> tuple[bool, list[str], int, int]:
    errors: list[str] = []
    mod_dir = ROOT / name
    manifest_path = mod_dir / "plugin.json"

    if not mod_dir.is_dir():
        return False, [f"Missing module directory: {mod_dir}"], 0, 0

    if not manifest_path.is_file():
        errors.append(f"Missing plugin.json in {name}")
    else:
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            for key in ("name", "displayName", "version", "description"):
                if not data.get(key):
                    errors.append(f"{name}/plugin.json missing '{key}'")
            prompts = data.get("suggestedPrompts", [])
            if isinstance(prompts, list) and len(prompts) > 3:
                errors.append(f"{name}/plugin.json has {len(prompts)} suggestedPrompts (max 3)")
        except Exception as exc:
            errors.append(f"{name}/plugin.json invalid JSON: {exc}")

    for req in ("README.md", "AGENTS.md", "rules/AGENTS.md"):
        if not (mod_dir / req).is_file():
            errors.append(f"Missing {name}/{req}")

    skills_dir = mod_dir / "skills"
    skill_files = list(skills_dir.glob("*/SKILL.md")) if skills_dir.is_dir() else []
    if not skill_files:
        errors.append(f"No SKILL.md files found under {name}/skills/")

    agents_dir = mod_dir / "agents"
    agent_files = list(agents_dir.glob("*.md")) if agents_dir.is_dir() else []
    if not agent_files:
        errors.append(f"No agent definitions found under {name}/agents/")

    return len(errors) == 0, errors, len(skill_files), len(agent_files)


def check_installations() -> dict[str, int | bool]:
    home = Path.home()

    def linked(src: Path, dst: Path) -> bool:
        if not dst.is_dir():
            return False
        if dst.resolve() == src.resolve():
            return True
        marker = dst / ".luma-managed"
        return marker.is_file() and Path(marker.read_text(encoding="utf-8-sig").strip()) == src

    ag_count = sum(linked(ROOT / m, home / ".gemini/config/plugins" / m) for m in MODULES)

    def skill_link(base: Path, src: Path) -> bool:
        return linked(src, base / src.name)

    all_skill_dirs = [f.parent for m in MODULES for f in (ROOT / m).glob("skills/*/SKILL.md")]
    codex_count = sum(skill_link(home / ".agents/skills", d) for d in all_skill_dirs)
    claude_count = sum(skill_link(home / ".claude/skills", d) for d in all_skill_dirs)
    windsurf_count = sum(skill_link(home / ".codeium/windsurf/skills", d) for d in all_skill_dirs)
    cursor_rule = home / ".cursor/rules/luma-ecosystem.mdc"
    cursor_ok = cursor_rule.is_file() and "# luma-managed:" in cursor_rule.read_text(encoding="utf-8", errors="ignore")
    extras = sum(
        skill_link(home / ".agents/skills", ROOT / "github/skills" / name)
        for name in ("define-goal", "cli-creator", "security-best-practices")
    )
    return {
        "antigravity_plugins": ag_count,
        "codex_skills": codex_count,
        "claude_skills": claude_count,
        "windsurf_skills": windsurf_count,
        "cursor_rule": cursor_ok,
        "extras": extras,
    }


def heal_environment() -> list[str]:
    actions: list[str] = []
    home = Path.home()
    state = Path(os.environ.get("LUMA_LIFE_HOME", home / ".luma-life")).expanduser()
    for sub in ("", "bin", "evolve/inbox", "evolve/snapshots", "custom-skills", "custom-templates", "custom-rules"):
        target = state / sub if sub else state
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
            actions.append(f"created {target}")

    link_dirs = [
        home / ".gemini/config/plugins",
        home / ".agents/skills",
        home / ".claude/skills",
        home / ".codeium/windsurf/skills",
        state / "bin",
    ]
    for d in link_dirs:
        if not d.is_dir():
            continue
        for entry in d.iterdir():
            if not entry.is_symlink():
                continue
            try:
                raw_target = os.readlink(entry)
            except OSError:
                continue
            if str(ROOT) in raw_target and not entry.exists():
                entry.unlink()
                actions.append(f"removed broken link {entry}")
    return actions


def run_tests() -> bool:
    all_passed = True
    print("-" * 40)
    print("Running unit tests...")
    for mod in (*MODULES, "luma-core"):
        tests_dir = ROOT / mod / "tests"
        if not tests_dir.is_dir():
            continue
        res = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "discover", "-s", str(tests_dir), "-v"],
            cwd=str(ROOT),
        )
        if res.returncode != 0:
            all_passed = False
    return all_passed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Luma Ecosystem health check")
    parser.add_argument(
        "--package-only",
        action="store_true",
        help="Validate package files without requiring active AI client links",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Run built-in unit tests for local CLI utilities",
    )
    parser.add_argument(
        "--heal",
        action="store_true",
        help="Create missing local state folders and remove broken Luma-owned symlinks",
    )
    parser.add_argument(
        "--origin",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)

    if args.origin:
        print(ORIGIN_TEXT)
        return 0

    if args.heal:
        healed = heal_environment()
        if healed:
            print("Heal actions:")
            for item in healed:
                print(f"  [heal] {item}")
        else:
            print("[OK] Nothing to heal.")

    print("Luma Ecosystem Doctor")
    print("=" * 40)
    package_ok = True
    total_skills = 0
    total_agents = 0

    for mod in MODULES:
        ok, errors, skills_count, agents_count = check_module(mod)
        total_skills += skills_count
        total_agents += agents_count
        status = "OK" if ok else "FAIL"
        print(f"[{status}] {mod} ({skills_count} skills, {agents_count} agents)")
        for err in errors:
            print(f"       - {err}")
        if not ok:
            package_ok = False

    installs = check_installations()
    linked_any = (
        int(installs["antigravity_plugins"]) > 0
        or int(installs["codex_skills"]) > 0
        or int(installs["claude_skills"]) > 0
        or int(installs["windsurf_skills"]) > 0
        or bool(installs["cursor_rule"])
    )
    print("-" * 40)
    print(f"Total packaged        : {total_skills} skills, {total_agents} agents")
    print(f"Antigravity linked    : {installs['antigravity_plugins']}/{len(MODULES)} plugins")
    print(f"Codex linked          : {installs['codex_skills']}/{total_skills} skills")
    print(f"Claude Code linked    : {installs['claude_skills']}/{total_skills} skills")
    print(f"Cursor rule           : {'OK' if installs['cursor_rule'] else 'not linked'}")
    print(f"Windsurf linked       : {installs['windsurf_skills']}/{total_skills} skills")

    # Runtime capabilities check (FTS5 + MCP + Luma Gate)
    sys.path.insert(0, str(ROOT / "luma-life" / "scripts"))
    try:
        import luma_memory

        fts_status = "OK (bm25)" if luma_memory.supports_fts5() else "fallback (LIKE)"
    except Exception as exc:
        fts_status = f"unavailable ({exc})"
    mcp_ok = (ROOT / "luma-life" / "scripts" / "luma_mcp.py").is_file() and (ROOT / "luma-life" / "mcp_config.json").is_file()
    gate_ok = (ROOT / "luma-build" / "scripts" / "luma_gate.py").is_file()
    print(f"SQLite FTS5           : {fts_status}")
    print(f"STDIO MCP server      : {'OK' if mcp_ok else 'MISSING'}")
    print(f"Luma Gate             : {'OK' if gate_ok else 'MISSING'}")

    if os.name == "posix":
        print(f"GitHub skills (Codex) : {installs['extras']}/3")
        if installs["codex_skills"] and installs["extras"] != 3:
            linked_any = False
    if installs["antigravity_plugins"] not in (0, len(MODULES)) or installs["codex_skills"] not in (0, total_skills):
        linked_any = False
    if args.test:
        if not run_tests():
            return 1

    if not package_ok:
        return 1

    if not linked_any and not args.package_only:
        print("[WARN] Luma Ecosystem links are missing or incomplete.")
        print("       Run 'bash install.sh' (macOS/Linux) or 'install.ps1' (Windows) first.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
