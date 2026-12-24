# Luma Ecosystem

**3.7.0** · [Example prompts](docs/prompts.md) · [Upgrade or roll back](docs/upgrade.md) · [Command guide](docs/guide.md) · [Workflows](docs/workflows.md)

Luma brings tasks, notes, spending and project plans into a local workspace. Use it on its own or connect its skills to your AI tools.

## Start here

Use Python 3.10 or newer with SQLite FTS5. Extract the entire package into a permanent folder. **Already using Luma?** [Follow the migration guide first](docs/upgrade.md).

| Platform | Open the app | Connect installed AI tools |
| --- | --- | --- |
| macOS | Double-click `Luma-Start.command` | Double-click `Luma-Install.command` |
| Windows | Double-click `Luma-Start.bat` | Double-click `Luma-Install.bat` |
| Linux | `python3 luma-life/scripts/luma_life.py app` | `bash install.sh` |

The interface and CLI are in English. On first launch choose your preferred assistant response language, your currency and your experience level. Your name is optional. Try adding a task, saving a note and opening your daily plan.

Setup detects Antigravity, Codex, Claude Code, Cursor and Windsurf. Restart connected tools after installation. If none are installed, the local app still works.

## Explore

- [Life](luma-life/README.md) manages your day, vault and personal plans.
- [Web](luma-web/README.md) helps you research and compare sources.
- [Desk](luma-desk/README.md) helps with files, documents and automation.
- [Build](luma-build/README.md) supports planning, implementation and testing.
- [Core](luma-core/README.md) adds optional macOS scheduling and backups.

Personal data lives in `~/.luma-life` unless you set `LUMA_LIFE_HOME`. Keep that directory and `~/.luma-recovery` private. External AI tools have their own data policies.

[Security](SECURITY.md) · [Principles](CHARTER.md) · [License](LICENSE)
