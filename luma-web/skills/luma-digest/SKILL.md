---
name: luma-digest
description: Summarize long articles, PDFs, reports, meeting transcripts, or YouTube/video notes into concise executive takeaways, key figures, and concrete action items.
---

# Luma Digest

Use this skill when the user shares a long URL, PDF, document, transcript, or notes and wants a fast, structured, high-signal summary.

## Output Structure
1. **3-Bullet Executive Summary:** The core conclusion in plain language (readable in 15 seconds).
2. **Key Facts, Numbers & Dates:** Extract concrete statistics, deadlines, names, or technical specs with zero guesswork.
3. **Important Caveats / Risks:** Note limitations, assumptions, or missing details in the source.
4. **Actionable Next Steps:** If the document implies decisions or tasks, list them as a short checklist.

## Rules
- Never invent details not present in the source material.
- If the user asks for a specific angle (e.g., cost, timeline, risks), prioritize that section first.

Respect local preferences in `~/.luma-life/preferences.md` or the legacy `tercihlerim.md` when compatible with the current request.
