# Security & Privacy Policy

Luma Ecosystem is designed to be **local-first, minimal, and transparent**.

## Privacy Guarantees
- **Zero telemetry:** Luma scripts do not collect analytics or phone home to external servers.
- **Local state:** Personal notes, tasks, expenses, profiles (`~/.luma-life/profile.json`), and custom upgrades (`~/.luma-life/custom-*`) stay strictly on your own machine.
- **Restrictive permissions:** Local CLI utilities apply `umask 0o077` so user state files remain readable only by your account.
- **AI provider note:** Anything you paste into an AI chat (Antigravity, Codex, Claude Code, Cursor, Windsurf) is governed by that provider's own privacy policy. Never paste passwords, payment cards, API keys, or government IDs into any AI prompt.

## Safety Design
- **Research ≠ Execution:** Proposals created in `luma-life evolve` are validated data files staged in `~/.luma-life/evolve/inbox/`. Embedded text is never executed as shell commands.
- **Snapshot & Rollback:** Setup stores unencrypted recovery copies under `~/.luma-recovery`. Keep them private. [Rollback](docs/upgrade.md) switches integrations without reverting live data.
- **Zip-Slip & Symlink Protection:** Both `luma-core restore` and `luma-life restore` validate archive entries before extraction, blocking absolute paths, `..` traversal, and symlink entries.
- **Local Dashboard CSP:** Generated `dashboard.html` includes a strict `Content-Security-Policy` meta tag (`default-src 'none'`) and HTML-escapes all user-supplied text.
- **Confirm Before Destructive Actions:** Assistant rules require explicit approval before deleting files, sending messages, or running irreversible commands.

## Reporting a Vulnerability
If you discover a security issue, please report it privately via **GitHub Security Advisories** on this repository (or open an issue without exposing sensitive exploit details).
