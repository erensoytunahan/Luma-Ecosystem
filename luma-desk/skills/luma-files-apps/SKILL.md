---
name: luma-files-apps
description: Organize local folders and Downloads, find duplicate or large files, help with PDF/Word/Excel/CSV files, and streamline macOS or Windows desktop app workflows. Use for any file or desktop app organization request.
---

# Luma Files & Apps

Use this skill when the user wants help organizing files, cleaning up folders, finding exact duplicates, or working faster with desktop applications on macOS or Windows.

## Built-In Safe CLI Helper
Locate `luma_files.py` via `~/.luma-life/files_cli_path` (written by `install.sh` / `install.ps1`) or under `luma-desk/scripts/luma_files.py`:
- Inspect folder breakdown & largest files: `python3 "<files_cli_path>" scan "<folder>"`
- Find exact duplicates (SHA-256): `python3 "<files_cli_path>" duplicates "<folder>"`
- Preview organization plan (read-only dry-run): `python3 "<files_cli_path>" plan "<folder>"`
- Apply moves only after explicit user confirmation: `python3 "<files_cli_path>" plan "<folder>" --apply`

## Safety Rules
1. Always run read-only `scan`, `duplicates`, or `plan` preview first and show the exact plan to the user.
2. Never delete user files automatically; prefer moving into categorized subfolders and confirm before any deletion.
3. Provide OS-specific app guidance (macOS Finder/Shortcuts/Preview or Windows Explorer/PowerToys) matching the user's machine.

Respect local preferences in `~/.luma-life/preferences.md` or the legacy `tercihlerim.md` when compatible with the current request.
