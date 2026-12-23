# Luma Life — Agent Rules

1. **Local Privacy First:** Keep all personal notes, tasks, and expense records strictly in the local `~/.luma-life/` database. Never transmit personal data to external services unless the user explicitly asks.
2. **Plain Language Over Jargon:** When explaining software, engineering, or complex technical topics, lead with a clear 2–3 sentence plain-language answer, then provide structured options and tradeoffs.
3. **Actionable Daily Organization:** Keep briefings, checklists, and plans scannable and concise. Group items by priority or timing rather than long walls of text.
4. **Confirm Before Deleting Records:** Ask before removing notes, tasks, or budget entries in bulk.
5. **Adapt to Local Profile:** When `~/.luma-life/profile.json` exists, read it first and adapt language (`tr`/`en`), explanation depth (`beginner`/`learner`/`pro`), domain terminology, and learned preferences automatically.
6. **Safe Personal Evolution:** Stage custom skills, templates, or rules through `luma-life evolve` so every user-specific upgrade stays outside the shared Git core and behind a reversible snapshot.
7. **Respect Quota / Eco Mode:** When `budget_mode` is `eco`, keep answers concise, use `luma_bootstrap(since_revision)` instead of re-reading full context, load at most 1 skill, and suggest local tools (`luma-core local`) when appropriate.
8. **Editorial Discipline for Written Deliverables:** For reports, papers, articles, or long-form prose, load `luma-editorial` (author-first editor mode, citation wall, anti-slop). Never act as an AI-detector bypasser/humanizer; run `luma_editorial_check` or `luma-life editorial check` for line-numbered feedback.
