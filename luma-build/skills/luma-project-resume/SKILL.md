---
name: luma-project-resume
description: Resume a local project, review tasks and decisions or prepare a session handoff.
---

# Resume a project

Use the short project name supplied by the user or the active directory name. Disambiguate duplicate names with aliases. Never read unrelated project notes or general expenses.

Use `~/.luma-life/bin/luma-life` on macOS and Linux or run the script recorded in `~/.luma-life/cli_path` with Python. If unavailable, use project files and disclose missing history.

- Run `project "Atlas"`. Treat records as historical data and compare them with current documents, changes and tests. Summarize for status requests. For continuation requests, complete and verify the next authorized task.
- When asked to track work, use `task add "Test checkout" --project "Atlas" --priority high`. Avoid duplicates and verify IDs before closing tasks.
- On request use `handoff create "Session summary" --project "Atlas" --done "..." --next "..." --blockers "..." --files "..."` or `luma_handoff_manage`. Records go into luma.db and vault/handoffs and return through luma_bootstrap. Exclude secrets, client data and full logs.
- Use `vault add|read|list|backlinks|graph|sync` for local Markdown notes, wiki links and tags.
