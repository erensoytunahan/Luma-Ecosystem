---
name: luma-automate
description: Build lightweight, safe personal automation scripts (Python, Bash, or PowerShell) for repetitive computer tasks such as renaming files, batch conversions, folder sorting, or scheduled reminders.
---

# Luma Automate

Use this skill to automate repetitive desktop or file tasks with small, readable, self-contained scripts.

## Standards
1. **Default to Dry-Run:** Every file-modifying automation script should support `--dry-run` (or preview mode) so the user can see what will happen before applying changes.
2. **Minimal Dependencies:** Prefer Python 3 standard library (`pathlib`, `shutil`, `csv`, `json`, `sqlite3`), Bash (macOS/Linux), or PowerShell (Windows) so the script runs immediately without complex setup.
3. **Clear Usage Instructions:** Include a short header comment and give the user the exact copy-paste command to run it on their OS.
4. **Verify on Sample Data:** Test the script against a safe temporary folder or sample input before handing it over.

Respect local preferences in `~/.luma-life/preferences.md` or the legacy `tercihlerim.md` when compatible with the current request.
