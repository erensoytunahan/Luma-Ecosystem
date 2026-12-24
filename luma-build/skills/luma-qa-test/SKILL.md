---
name: luma-qa-test
description: Practical bug hunting, unit/smoke test writing, edge-case verification, and pre-delivery quality checks. Use when testing a feature, hunting bugs, or verifying a fix.
---

# Luma QA & Test

Use this skill to verify that code, scripts, or projects actually work reliably before calling them done.

## Verification Checklist
1. **Normal Use (Happy Path):** Confirm the main user flow succeeds cleanly.
2. **Edge Cases:** Test empty inputs, invalid formats, missing files, and boundary values.
3. **Automated Basic Tests:** Write or run lightweight unit/smoke tests and verify they pass with real terminal output.
4. **Bug Triage:** List any failing case clearly with reproduction steps, severity, and a direct fix recommendation.

Exercise narrow and wide layouts, keyboard navigation, empty, populated and error states. Use disposable data. Add regression tests and report commands, outcomes and unverified platforms.

Respect local preferences in `~/.luma-life/preferences.md` or the legacy `tercihlerim.md` when compatible with the current request.

If no project linter exists, use `~/.luma-life/tools/ruff-0.17.8/bin/ruff check --isolated --no-cache --select F821,F811,F823 -- FILE` when installed. Do not auto-fix.

Run `python3 ~/.agents/skills/luma-qa-test/scripts/cargo_checks.py scripts/example.py` at the project root for static checks and test suggestions. Optional local mappings such as `{"example":"example example_api"}` belong in untracked `test-rules.local.json`.
