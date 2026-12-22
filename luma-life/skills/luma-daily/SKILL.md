---
name: luma-daily
description: Daily and weekly briefings, personal tasks, reminders, notes, travel or shopping lists, and simple local expense tracking via ~/.luma-life/. Use for everyday organization and personal planning.
---

# Luma Daily

Use this skill for everyday personal organization: daily briefings, tasks, notes, routines, travel/weekend plans, shopping lists, and simple spending tracking.

## Local CLI Integration
When the user wants persistent tasks, notes, or expense tracking, locate the installed `luma_life.py` path by reading `~/.luma-life/cli_path` (created automatically by `install.sh` / `install.ps1`). If that file is absent, look for `luma-life/scripts/luma_life.py` inside the user's `Luma-Ecosystem` folder.

Run with `python3 "<cli_path>"` (macOS/Linux) or `python "<cli_path>"` (Windows):
- Daily summary: `brief`
- Tasks: `task add "..." --due YYYY-MM-DD --priority high` / `task list` / `task done <id>`
- Notes: `note add "..." --body "..." --tag <tag>` / `note search "<query>"`
- Budget: `budget status` / `budget add --amount <num> --category <cat> --note "..."`

## Output Style
- Present daily/weekly plans cleanly with short bullet points grouped by time or priority.
- Keep everything local to `~/.luma-life/` and ask before deleting saved records.

Varsa `~/.luma-life/tercihlerim.md` dosyasındaki dil ve iş akışı tercihlerini mevcut istekle uyumlu olduğu ölçüde kullan.

Görev ve notları bir projeye bağlamak için `--project "Ad"` ekle. Proje özeti için `project "Ad"`, yerel pano için `dashboard` çalıştır. Tarih vermek bildirim kurmaz. Bütçe limiti sıfırsa kullanıcı bir sınır belirlememiştir.
