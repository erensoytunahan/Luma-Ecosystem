# Luma guide

[Start here](../README.md) · [Migration](upgrade.md)

For every example, replace `luma-life` with `python3 luma-life/scripts/luma_life.py` if the shortcut is outside your PATH. On Windows use `py -3` in place of `python3`.

## Modules (31 Skills · 7 Agents · Zero-Dep MCP & FTS5)

| Module | Role | Scope |
| :--- | :--- | :--- |
| **`luma-web`** | Multi-source web research, product & travel comparison, digest summarization, and fact-checking | 5 skills, 1 agent (`luma-web/`) |
| **`luma-desk`** | File & folder analysis (`luma_files.py`), PDF/Excel help, troubleshooting, automation, and writing | 6 skills, 2 agents (`luma-desk/`) |
| **`luma-build`** | Lightweight 1-page PRD planning, clean coding, QA testing, visual checks, project memory, and deterministic **Luma Gate** | 12 skills, 3 agents (`luma-build/`) |
| **`luma-life`** | Zero-dep **STDIO MCP server** (`25` tools), Turkish-safe **SQLite FTS5 memory**, adaptive profile (`eco` quota mode), safe R&D inbox, live `127.0.0.1` web app, tasks/notes/budget | 8 skills, 1 agent (`luma-life/`) |

---

## Adaptive Profile, Safe R&D & Updates

- **Live Local Web App (`luma-life app`):** An interactive local-only workspace (`127.0.0.1`, CSRF-protected, strict CSP) with tasks, notes, expenses, English controls and configurable assistant preferences, **clickable Mini-Obsidian note reader/editor**, one-click **Close Session (Pulse)**, and upgrade inbox.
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
