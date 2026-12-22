---
name: luma-project-plan
description: Turn a project or feature idea into a clean 1-page PRD and milestone roadmap without heavy enterprise bureaucracy. Use when starting a new project, app, or multi-step feature.
---

# Luma Project Plan

Use this skill when starting a new project or planning a multi-step feature so the work stays organized from day one.

## 1-Page Project Plan Template
Create `docs/PLAN.md` (or use `templates/proje-plani-prd.md`) with only these essential sections:
1. **Goal (2–3 sentences):** What are we building and who uses it?
2. **In Scope (Now) vs. Out of Scope (Later):** Prevents feature creep.
3. **Milestones (3–5 steps):**
   - `M1`: Core working version (MVP)
   - `M2`: Key improvements & polish
   - `M3`: Testing & ready-to-use packaging
4. **Definition of Done:** 3–4 simple, checkable criteria confirming the project works.

## Rule
- Keep it under 1 page. Never block a quick bug fix or tiny script with planning paperwork.
- **Profile-Adapted Persistent Plans:** Read `~/.luma-life/profile.json` first and prefer creating persistent, domain-adapted plans (`prd`, `gdd`, `research_plan`, `story_brief`, `goal_plan`, `roadmap`, or any custom kind) with milestones and custom sections via MCP `luma_plan_manage` or CLI:
  ```bash
  luma-life plan create "My Project" --project MyProj
  luma-life plan section 1 --heading "Budget Constraints" --content "Keep costs under $20/mo"
  luma-life plan milestone-add 1 "Ship MVP" --due 2026-12-30
  luma-life plan export 1 --output docs/PLAN.md
  ```

Mevcut projede önce README, testler, ilgili kaynaklar ve yerel değişikliklerden mevcut durumu çıkar. Mevcut planı güncelle veya planı yanıtta ver. Yeni bir belgeyi yalnızca gerekli olduğunda oluştur. Çok bileşenli işlerde bağımlılıkları, veri geçişini, başarısızlık durumunu ve geri alma yolunu her aşamanın kabul ölçütüyle eşleştir.

Varsa `~/.luma-life/tercihlerim.md` dosyasındaki dil ve iş akışı tercihlerini mevcut istekle uyumlu olduğu ölçüde kullan.
