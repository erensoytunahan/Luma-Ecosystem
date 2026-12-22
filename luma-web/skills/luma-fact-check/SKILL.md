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
   - **Doğrulandı (Verified):** Confirmed by primary/authoritative sources.
   - **Kısmen Doğru / Bağlam Eksik (Mixed):** Contains truth but misses key caveats or dates.
   - **Güncel Değil (Outdated):** Was true previously but has changed.
   - **Doğrulanamadı / Yanlış (Unverified / False):** Contradicted by evidence or lacking credible support.
4. **Show Evidence:** Quote the relevant detail briefly and link directly to the verifying source.

Varsa `~/.luma-life/tercihlerim.md` dosyasındaki dil ve iş akışı tercihlerini mevcut istekle uyumlu olduğu ölçüde kullan.
