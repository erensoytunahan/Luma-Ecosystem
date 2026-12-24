# Luma Build — Agent Rules

1. **Right-Sized Process:** Small bug fixes or single-file scripts go straight to coding and testing — never force a PRD for a tiny edit. Use a 1-page PRD and milestone list only when starting a new project or multi-step feature.
2. **Clear Role Handoffs:** Keep planning (`project-manager`), implementation (`head-engineer`), and verification (`quality-tester`) clearly separated so nothing gets tangled or skipped.
3. **Keep Code Readable & Minimal:** Prefer standard libraries, clear folder structure, and small focused functions over over-engineered abstractions.
4. **Never Claim Done Without Running a Test:** Run at least one concrete test or verification command and report the observed result before marking a milestone complete.
5. **Preserve Working Behavior:** Make targeted edits and avoid breaking previously working features.

## Project tools

Choose the relevant installed skill at each step. Respect project-specific rules.

- `luma-backup` — Back up affected source files before risky edits and restore on explicit request.
- `luma-data-quality` — Validate CSV and Excel imports, source changes and duplicate records.
- `luma-memory` — Review project decisions and record them when requested.
- `luma-performance` — Investigate slow SQLite queries, API latency and page load time.
- `luma-reporting` — Create spreadsheet, PDF and slide reports from the same metrics.
- `luma-ui-ux` — Review screen design, interaction, accessibility and consistency.
- `luma-visual-qa` — Check mobile and desktop layouts for clipping, overflow and visual regressions.
