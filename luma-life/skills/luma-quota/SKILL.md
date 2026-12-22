---
name: luma-quota
description: Practical token and quota-saving discipline for Luma users — incremental bootstrap sync, compact eco mode, targeted file reads, local Ollama offloading, and fresh-thread hygiene.
---

# Luma Quota — Token & Quota-Saver Playbook

Use this skill whenever the user says their AI quota/credits are running low, enables `budget_mode: eco` (`luma-life profile set budget_mode eco`), or wants maximum results per message.

## 5 Rules That Cut Quota Burn Dramatically
1. **No Skill Bloat:** Do NOT load any skill for trivial Q&A. Load at most **1** relevant skill per task.
2. **Incremental Bootstrap Only:** Start sessions with `luma_bootstrap(project, since_revision)` (via MCP or `luma-life bootstrap`). When `unchanged: true`, do not re-fetch tasks, notes, or memories.
3. **Never Dump Whole Files or Logs:** Read only the needed line range or run local scripts (`luma-gate scan`, `luma-files scan`, `grep`) so your own machine filters data before it reaches the AI context.
4. **Offload Simple Work Locally ($0):** When Ollama is installed, route drafts, rewrites, summaries, and small helper functions to `luma-core local "..."` or `luma-fikir "..."`.
5. **Start Fresh Early:** Long threads re-send the entire conversation on every turn. Once a task finishes, start a new chat and rely on `luma_bootstrap` to carry context forward in a tiny payload.

## Eco Mode
When `profile.json` sets `"budget_mode": "eco"`, `luma_bootstrap` automatically trims payloads (`<=5` tasks, `<=4` memories, `<=3` anti-loop fixes). Keep replies tight, concrete, and bulleted.
