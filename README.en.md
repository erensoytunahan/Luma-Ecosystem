# Luma Ecosystem

> [Türkçe](./README.md) | **English**

A **local-first, adaptive personal AI toolkit** for everyday research, desktop productivity, lightweight software building, and personal organization.

Works natively across **Antigravity**, **Codex**, **Claude Code**, **Cursor**, and **Windsurf** on **macOS**, **Linux**, and **Windows**.

---

## Modules (28 Skills · 7 Agents)

| Module | Role | Scope |
| :--- | :--- | :--- |
| **`luma-web`** | Multi-source web research, product & travel comparison, digest summarization, and fact-checking | 5 skills, 1 agent (`luma-web/`) |
| **`luma-desk`** | File & folder analysis (`luma_files.py`), PDF/Excel help, troubleshooting, automation, and writing | 6 skills, 2 agents (`luma-desk/`) |
| **`luma-build`** | Lightweight 1-page PRD planning, clean coding, QA testing, visual checks, and project memory | 11 skills, 3 agents (`luma-build/`) |
| **`luma-life`** | Adaptive user profile (`init`/`profile`), safe R&D inbox (`evolve`), tasks/notes/budget, backup/restore, and local HTML dashboard | 6 skills, 1 agent (`luma-life/`) |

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

- **Live Local Web App (`luma-life app`):** An interactive local-only workspace (`127.0.0.1`, CSRF-protected, strict CSP) where you add/complete tasks, save notes, track expenses, switch TR/EN profile settings, and manage upgrades without touching the terminal.
  ```bash
  luma-life app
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
