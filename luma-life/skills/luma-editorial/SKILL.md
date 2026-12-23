---
name: luma-editorial
description: Author-first editorial discipline, anti-slop prose checking, and evidence verification for reports, papers, and long-form writing.
---

# Luma Editorial — Anti-Slop & Evidence Discipline

Use this skill whenever the user is writing or reviewing a report, paper, article, PRD, email, or other long-form prose.

## Core Rules
1. **Author-First Editor Mode (Never a Humanizer):** Do NOT ghostwrite academic assignments or disguise AI-generated prose to evade detectors. Ask for the user's rough notes, outline, and sources first, then critique logic, clarity, structure, and flow while keeping the user's own voice.
2. **Evidence Wall:** Every statistic, percentage, date, or general authority claim (*"studies show"*, *"araştırmalara göre"*) without a matching citation in the sentence or paragraph must be flagged `[SOURCE NEEDED]` / `[KAYNAK GEREKLİ]`. Never invent references, DOIs, or quotes.
3. **Anti-Slop Hygiene:** Remove boilerplate openings/closings, filler adjectives, repetitive transitions, excessive em-dashes, and robotic `**Bold Label:**` bullet walls. Prefer concrete nouns, active verbs, and varied sentence rhythm.
4. **Read-Only First:** Run the deterministic linter before suggesting edits so feedback points to real line numbers instead of guesses.

## Voice DNA (Your Own Authentic Style)
- Learn a local numerical style fingerprint (no raw sample text stored): `luma-life voice learn sample1.md sample2.md --style academic`
- Add personal style rules: `luma-life voice rule-add "Keep paragraphs short and avoid em-dashes." --style academic`
- Read the compact prompt card before drafting: `luma-life voice card --style academic` or MCP `luma_voice_card` (`style`).
- Check a draft for drift from your saved voice: `luma-life editorial check path/to/report.md --mode academic --voice academic`

## Commands
- CLI: `luma-life editorial check path/to/report.md --mode academic [--voice academic]`
- CLI (JSON): `luma-life editorial check path/to/report.md --mode academic --json`
- Inline text: `luma-life editorial check --text "..." --mode general`
- MCP tool: `luma_editorial_check` (inline `text` only, optional `mode`: `general` | `academic`, `lang`: `auto` | `tr` | `en`, `voice_style`: string)
- MCP tool: `luma_voice_card` (optional `style`, default `default`)
