---
name: luma-gate
description: Deterministic project stack detection, 100% static secret/security/AI-slop scanning (with redacted findings), content-tree-bound verification receipts, and optional Git pre-commit hook.
---

# Luma Gate — Deterministic Quality & Security Gate

Use this skill before claiming a coding task is done, before committing, or when auditing a project folder for secrets and risky patterns.

## Safety Boundary
- **`detect` and `scan` are 100% static:** They only read files (never import or execute untrusted project code). Symlinks escaping the project root are flagged and skipped. Secrets are always redacted in output.
- **`verify` is CLI-only:** Runs an explicit test command (`--test-cmd`) and binds the PASS/FAIL receipt to `head_sha`, `index_tree_sha` (`git write-tree`), and `worktree_diff_sha`.

## Commands
```bash
# Detect stack & suggested test command
luma-gate detect .

# Static secret, safety, and AI-slop scan
luma-gate scan .
luma-gate scan --staged .

# Full receipt with explicit test command (records into ~/.luma-life/luma.db)
luma-gate verify . --test-cmd python3 -m unittest

# Optional pre-commit static scan hook (never overwrites unmanaged hooks)
luma-gate install-hook .
```
