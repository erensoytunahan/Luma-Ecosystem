# Luma Ecosystem — Workspace Instructions

This repository is **Luma Ecosystem**, a local-first, zero-dependency personal AI toolkit (`Antigravity`, `Codex`, `Claude Code`, `Cursor`, `Windsurf`).

You can use Luma in two ways:
1. **Folder-only mode (no global install needed):** Simply open this folder in your AI tool and use the scripts/skills directly below.
2. **Global install (available in all projects):** Double-click `Luma-Install.command` (macOS) or `Luma-Install.bat` (Windows), or run `bash install.sh` / `powershell -ExecutionPolicy Bypass -File .\install.ps1`.

For the standalone visual app with zero terminal commands, double-click `Luma-Start.command` (macOS) or `Luma-Start.bat` (Windows).

## Modules & Entry Points
- **`luma-life/`** — Tasks, notes, budget, FTS5 memory, session handoffs, Obsidian-compatible vault, adaptive plans, weekly R&D, editorial checker, Voice DNA.
  - CLI: `python3 luma-life/scripts/luma_life.py <command>`
  - STDIO MCP server (23 tools): `python3 luma-life/scripts/luma_mcp.py`
  - Live web app (`127.0.0.1`): `python3 luma-life/scripts/luma_life.py app`
- **`luma-build/`** — Lightweight PRD planning, clean coding, QA testing, and deterministic static scanner (`python3 luma-build/scripts/luma_gate.py scan .`).
- **`luma-desk/`** — Safe file/folder analysis (`luma-desk/scripts/luma_files.py`), documents, slides, troubleshooting, and personal automation.
- **`luma-web/`** — Multi-source research, comparisons, summarization, and fact-checking.

## Core Safety & Privacy Rules
1. **Local Privacy First:** Keep all personal notes, tasks, memories, and expenses strictly in `~/.luma-life/` (or `LUMA_LIFE_HOME`). Never read or expose `expenses` inside R&D briefs.
2. **Adapt to User Profile:** If `~/.luma-life/profile.json` exists, match the preferred assistant response language (`en`/`tr`), skill level (`beginner`/`learner`/`pro`), domain, tone, and `eco` quota mode.
3. **Read-Only Editorial & Voice DNA:** For reports, papers, or long-form writing, use `luma-life/skills/luma-editorial/SKILL.md` (`editorial check` / `voice card`). Never ghostwrite or act as an AI-detector bypasser/humanizer; flag unsourced claims as `[SOURCE NEEDED]`.
4. **Safe Evolution:** Stage custom skills/templates/rules via `luma-life evolve propose` (gated, `pending` only). Never modify the shared Git core for user-specific tweaks.
5. **Confirm Before Destructive Actions:** Ask before bulk deletes, moving user files, or applying `evolve` proposals.
