---
name: luma-fact-check
description: Verify factual claims, news items, rumors, statistics, or outdated advice against current authoritative sources. Use when the user asks to double-check information or confirm whether something is true and up to date.
---

# Luma Fact Check

Use this skill to verify claims, news, quotes, technical specs, or rumors before the user relies on them.

## Verification Steps
1. **Extract Checkable Claims:** Break the user's text or question into concrete factual statements (who, what, when, numbers).
2. **Check Primary Sources:** Prioritize official announcements, primary documentation, government/institutional records, or reputable reporting over social media posts.
3. **Label Confidence Clearly:**
   - **Verified:** Confirmed by primary/authoritative sources.
   - **Mixed:** Contains truth but misses key caveats or dates.
   - **Outdated:** Was true previously but has changed.
   - **Unverified / False:** Contradicted by evidence or lacking credible support.
4. **Show Evidence:** Quote the relevant detail briefly and link directly to the verifying source.

Respect local preferences in `~/.luma-life/preferences.md` or the legacy `tercihlerim.md` when compatible with the current request.
