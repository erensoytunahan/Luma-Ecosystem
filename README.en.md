# Luma Ecosystem

> [Türkçe](./README.md) | **English**

A **local-first, adaptive personal AI toolkit** for everyday research, desktop productivity, lightweight software building, and personal organization.

Works natively across **Antigravity**, **Codex**, **Claude Code**, **Cursor**, and **Windsurf** on **macOS**, **Linux**, and **Windows**.

---

## What's New in v3.6.1-way-of-avci
- **Cross-Platform Weekly R&D Scheduler (`luma-life schedule`):** Safe **report-only** scheduler for macOS (`launchd`), Linux (`cron`), and Windows (`schtasks`) supporting `enable`, `disable`, `status`, and `--dry-run`. Never passes `--auto-apply`.
- **Windows `install.ps1` Parity:** Now registers `gate_cli_path`, `mcp_server_path`, and prints the `mcp-config` setup command just like `install.sh`.
- **Code Hygiene & Version Sync:** Extracted static HTML dashboard into `luma_dashboard.py`, modernized `luma-core/qwen_mcp.py`, closed SQLite context-manager connections deterministically (`closing(...)`), and synced all four `plugin.json` manifests plus `luma-mcp` to `3.6.1` (`25` native MCP tools + portable root `.mcp.json`).
- **Refreshed Guides:** Updated `BASLANGIC.md`, `LUMA_REHBERI.md`, and `PROMPT_BOOK.md` with Pulse, Vault, Plans, Friction, Pack, and Schedule workflows.
- **Editorial Discipline & Anti-Slop Check (`luma-life editorial check` + `luma-editorial` skill):** Read-only TR/EN linter for clichés, robotic bold-label lists, unsourced claims (`[SOURCE NEEDED]`), and flat sentence cadence (`--mode academic`). Never auto-rewrites prose; also exposed via MCP as `luma_editorial_check`.
- **Two-Stage Personal R&D & Pruning (`luma-life evolve brief` / `review`):** Extracts a privacy-safe 14-day brief excluding `expenses` (`luma_evolve_brief`), stages AI-tailored proposals behind PII + `luma-gate` checks strictly as `pending` (`luma_evolve_propose`), and reviews applied upgrades after 14 days for keep/revise/prune (`luma_evolve_review`).
- **Voice DNA & Style Drift (`luma-life voice learn` / `card` + `--voice`):** Learns a local numerical writing fingerprint (`voice_dna.json`, zero raw text stored) across context styles (`default`, `academic`, `work`), exposes `luma_voice_card` via MCP, and flags voice drift inside `editorial check --voice`.

## What's New in v3.5.0-way-of-avci
- **Tabbed Web App + `Cmd/Ctrl+K` Command Palette (`luma_ui.py`):** Modular UI extracted from `luma_server.py` (`All`, `Today & Pulse`, `Plans`, `Vault & Graph`, `Evolve & R&D`), live quick search (`Cmd/Ctrl+K`), persisted dark/light theme, and strictly zero `.innerHTML`.
- **Closed-Loop Friction Tracking (`luma-life friction`):** Recurring `(project, fingerprint)` events across **2+ distinct sessions** automatically feed weekly R&D candidates and reopen if they recur after resolution.
- **Personalized Weekly Auto-R&D (`luma-life pulse weekly [--auto-apply]`):** Generates `vault/weekly/YYYY-Www.md` from profile, 7-day activity, and friction signals. With `--auto-apply`, snapshots state first and auto-applies only `luma-gate` (`>= 90/100`) verified upgrades into isolated `~/.luma-life/custom-*`.
- **Shareable Packs (`luma-life pack export/import`):** Packages and installs `custom-skills`, `custom-templates`, and `custom-rules` as `.luma-pack.zip` behind SHA-256, Zip-Slip, symlink, PII, and `luma-gate` walls.
- **Hardening & MCP PII Redaction (`v3.5.0`):** `18` native MCP tools (adds `luma_pulse_weekly`, `luma_friction_log`, `luma_friction_candidates`), automatic PII/secret redaction, and `state_dir`/`vault_dir` symlink guards.

---

## Modules (31 Skills · 7 Agents · Zero-Dep MCP & FTS5)

| Module | Role | Scope |
| :--- | :--- | :--- |
| **`luma-web`** | Multi-source web research, product & travel comparison, digest summarization, and fact-checking | 5 skills, 1 agent (`luma-web/`) |
| **`luma-desk`** | File & folder analysis (`luma_files.py`), PDF/Excel help, troubleshooting, automation, and writing | 6 skills, 2 agents (`luma-desk/`) |
| **`luma-build`** | Lightweight 1-page PRD planning, clean coding, QA testing, visual checks, project memory, and deterministic **Luma Gate** | 12 skills, 3 agents (`luma-build/`) |
| **`luma-life`** | Zero-dep **STDIO MCP server** (`25` tools), Turkish-safe **SQLite FTS5 memory**, adaptive profile (`eco` quota mode), safe R&D inbox, live `127.0.0.1` web app, tasks/notes/budget | 8 skills, 1 agent (`luma-life/`) |

---

## Quick Install

**Requirement:** **Python 3.9+**

### macOS / Linux
```bash
printf "Repository URL: " && read -r repo
git clone --single-branch --branch way_of_avci "$repo" Luma-Ecosystem
cd Luma-Ecosystem
bash install.sh
```

`install.sh` automatically detects installed AI tools (`antigravity`, `codex`, `claude`, `cursor`, `windsurf`). To target specific clients:
```bash
bash install.sh antigravity codex
bash install.sh claude cursor windsurf
```

### Windows (PowerShell)
```powershell
$repo = Read-Host "Repository URL"
git clone --single-branch --branch way_of_avci "$repo" Luma-Ecosystem
cd Luma-Ecosystem
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

To verify health and run unit tests:
```bash
python3 doctor.py --test
```

To clean broken Luma-owned links or missing local state directories:
```bash
python3 doctor.py --heal
```

---

## Adaptive Profile, Safe R&D & Updates

- **Live Local Web App (`luma-life app`):** An interactive local-only workspace (`127.0.0.1`, CSRF-protected, strict CSP) with tasks, notes, expenses, TR/EN profile settings, **clickable Mini-Obsidian note reader/editor**, one-click **Close Session (Pulse)**, and upgrade inbox.
  ```bash
  luma-life app
  ```
- **One-Click Session Pulse (`luma-life pulse open` / `close`):** `open` outputs a compact, quota-saving `eco_prompt` combining your latest handoff, top 3 open tasks, next milestone, and `anti_loop` warnings; `close` aggregates today's progress into a Handoff Note mirrored to the Obsidian vault and syncs plans. The web app also includes a 1-step **First-Run Onboarding Wizard**, unified **Vault search**, and smart `[[WikiLink]]` suggestions.
  ```bash
  luma-life pulse open --project Atlas
  luma-life pulse close --project Atlas
  ```
- **Session Handoff Notes (`luma-life handoff`) & Obsidian-Compatible Vault (`luma-life vault`):** Save structured handoffs (`done`/`next`/`blockers`) so you can close long chats to save quota and resume cleanly via `luma_bootstrap`. Open `~/.luma-life/vault/` directly in **Obsidian** for YAML frontmatter, `[[WikiLinks]]`, `#tags`, automatic backlinks, and the built-in clickable SVG knowledge graph.
  ```bash
  luma-life handoff create "End of sprint" --project Atlas --done "API done" --next "Add tests"
  luma-life vault add "Architecture" "See [[Atlas]] #design" --project Atlas
  luma-life vault sync
  ```
- **Adaptive Plans, PRDs & Milestones (`luma-life plan`):** Auto-adapts plan format to your profile (`prd`, `gdd`, `research_plan`, `story_brief`, `roadmap`, `goal_plan`, or any custom kind), supports custom sections, milestones, task promotion, and Markdown export:
  ```bash
  luma-life plan create "My Project" --project Atlas
  luma-life plan section 1 --heading "Budget" --content "Keep under $20/mo"
  luma-life plan export 1 --output docs/PLAN.md
  ```
- **Adaptive Profile (`luma-life init` / `profile`):** Tailors language (`tr`/`en`), skill level (`beginner`/`learner`/`pro`), domain/profession, tone, and learned preferences in `~/.luma-life/profile.json`.
  ```bash
  luma-life init
  luma-life profile show
  luma-life profile learn "Prefer concise bullet lists"
  ```
- **Safe Personal R&D (`luma-life evolve`):** Analyzes your local profile and task counts (`analyze`) to stage tailored domain packs and rules in `~/.luma-life/evolve/inbox/`. Applying a skill takes an automatic snapshot, writes strictly outside the shared Git core (`~/.luma-life/custom-*`), and auto-links it into your detected AI tools (`rollback` cleanly unlinks it).
  ```bash
  luma-life evolve analyze
  luma-life evolve inbox
  luma-life evolve apply <proposal-id>
  luma-life evolve rollback <snapshot-id>
  ```
- **Zero-Dependency STDIO MCP Server (`luma-mcp`):** Connect Claude Code, Cursor, Codex, Windsurf, or Antigravity natively to Luma's local FTS5 memory, bootstrap snapshot, tasks, notes, profile, and static Luma Gate scanner. Print ready-to-use config with:
  ```bash
  luma-life mcp-config
  ```
- **SQLite FTS5 Memory & Single-Call Bootstrap:**
  ```bash
  luma-life memory add "Shader fix" "Watch /var vs /private/var symlinks" --kind anti_loop --project Atlas
  luma-life memory search "symlink" --project Atlas
  luma-life bootstrap --project Atlas
  ```
- **Deterministic Luma Gate (`luma-gate`):** 100% static secret (redacted), safety, symlink-escape, and AI-slop scanner + CLI-only content-tree-bound verification receipts (`git write-tree`):
  ```bash
  luma-gate detect .
  luma-gate scan .
  luma-gate verify . --test-cmd python3 -m unittest
  ```
- **Cross-Platform Backup & Restore:**
  ```bash
  luma-life backup --output ~/Desktop/luma-backup.zip
  luma-life restore ~/Desktop/luma-backup.zip
  ```
- **Single-Command Updater (`luma_update.py`):** Takes a local snapshot before pulling fast-forward updates from `way_of_avci` and runs verification tests afterward.
  ```bash
  python3 luma_update.py --check
  python3 luma_update.py
  ```

---

## Privacy & Security

Luma is **local-first with zero telemetry**. Your database (`luma.db`), profile, backups, and custom upgrades stay inside `~/.luma-life/`.

- Security & privacy details: **[SECURITY.md](./SECURITY.md)**
- License: **[MIT](./LICENSE)**
