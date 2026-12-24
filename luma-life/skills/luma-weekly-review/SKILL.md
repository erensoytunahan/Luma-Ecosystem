---
name: luma-weekly-review
description: Weekly personal review and planning ritual — summarizes completed tasks, overdue items, recent notes, and monthly spending, and helps pick the top 3 priorities for next week.
---

# Luma Weekly Review

Use this skill for a calm, 5-minute weekly check-in and planning session.

## Workflow
1. **Pull Local State:** If `luma_life.py` is available (via `~/.luma-life/cli_path`), run `python3 "<cli_path>" weekly --save` to generate the factual recap and save it to `~/.luma-life/reports/`.
2. **Review Clearly:**
   - Wins: Tasks completed in the last 7 days.
   - Loose Ends: Overdue or high-priority open tasks.
   - Spending Snapshot: Month-to-date spending vs. monthly cap.
3. **Plan Next Week:** Propose the **Top 3 priorities** for the upcoming week and ask the user what should be added, deferred, or dropped.

Respect local preferences in `~/.luma-life/preferences.md` or the legacy `tercihlerim.md` when compatible with the current request.
