#!/usr/bin/env python3
"""Luma Life — Local-first personal organizer CLI (tasks, notes, budget, daily brief)."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import webbrowser
import zipfile
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import luma_evolve  # noqa: E402
import luma_memory  # noqa: E402
import luma_plans  # noqa: E402
import luma_profile  # noqa: E402
import luma_vault  # noqa: E402

ORIGIN_TEXT = (
    "way_of_avci\n"
    "Made by avci (avcomr), alongside Orbit.\n"
    "A gift for all beloved users.\n"
    "avci was here."
)

DEFAULT_CURRENCY = "TRY"
DEFAULT_MONTHLY_CAP = 0.0
VALID_PRIORITIES = ("low", "normal", "high")
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def state_dir() -> Path:
    custom = os.environ.get("LUMA_LIFE_HOME")
    base = Path(custom).expanduser() if custom else (Path.home() / ".luma-life")
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    return base


def db_path() -> Path:
    return state_dir() / "luma.db"


def get_conn() -> sqlite3.Connection:
    conn = luma_memory.get_conn()
    if os.name == "posix" and db_path().exists():
        db_path().chmod(0o600)
    return conn


def current_month() -> str:
    return dt.date.today().strftime("%Y-%m")


def now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def get_setting(conn: sqlite3.Connection, key: str, default: str) -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return str(row["value"]) if row else default


def validate_amount(value: float, allow_zero: bool = False) -> float:
    if not math.isfinite(value):
        raise ValueError("Tutar geçerli bir sayı olmalıdır.")
    if allow_zero:
        if value < 0:
            raise ValueError("Tutar negatif olamaz.")
    else:
        if value <= 0:
            raise ValueError("Tutar 0'dan büyük olmalıdır.")
    return float(value)


def validate_date(value: str) -> str:
    if not value:
        return ""
    try:
        dt.date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Tarih YYYY-AA-GG biçiminde olmalıdır (ör. 2026-12-20).") from exc
    return value


def validate_month(value: str) -> str:
    if not MONTH_RE.match(value):
        raise ValueError("Ay YYYY-AA biçiminde olmalıdır (ör. 2026-12).")
    return value


def core_panel() -> str:
    path = state_dir() / "core.json"
    if not path.exists():
        return ""
    try:
        data = json.loads(path.read_text())
        alerts = "".join(f"<li>{html.escape(str(a))}</li>" for a in data["alerts"])
        details = html.escape(f"Kontrol {data['time']} · Model {data['model']} · Yedek {data['backup']}")
        return (f'<section class="card"><h2>Luma Core</h2><div>{details}</div>'
                f'<details open><summary>Bildirimler ({len(data["alerts"])})</summary>'
                f'<ul>{alerts}</ul></details></section>')
    except (OSError, ValueError, KeyError, TypeError):
        return '<p>Core durum kaydı okunamadı.</p>'


def cmd_brief(args: argparse.Namespace) -> int:
    month = validate_month(args.month) if args.month else current_month()
    conn = get_conn()
    today = dt.date.today().isoformat()

    total_open = int(conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 0").fetchone()[0])
    open_tasks = conn.execute(
        """
        SELECT id, title, due_date, priority, project
        FROM tasks
        WHERE done = 0
        ORDER BY
            CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
            CASE WHEN due_date = '' THEN 1 ELSE 0 END,
            due_date ASC,
            id ASC
        LIMIT 10
        """
    ).fetchall()

    recent_notes = conn.execute(
        "SELECT id, title, tag, created_at, project FROM notes ORDER BY id DESC LIMIT 5"
    ).fetchall()

    currency = get_setting(conn, "currency", DEFAULT_CURRENCY)
    cap = float(get_setting(conn, "monthly_cap", str(DEFAULT_MONTHLY_CAP)))
    currency_rows = conn.execute(
        """
        SELECT currency, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS cnt
        FROM expenses
        WHERE month = ?
        GROUP BY currency
        ORDER BY currency ASC
        """,
        (month,),
    ).fetchall()

    print(f"# Luma Günlük Özet — {today}")
    print("")
    print(f"## Açık Görevler ({total_open})")
    if not open_tasks:
        print("- Açık görev yok.")
    else:
        for row in open_tasks:
            due = f" (son: {row['due_date']})" if row["due_date"] else ""
            prio = f"[{row['priority']}] " if row["priority"] != "normal" else ""
            print(f"- #{row['id']} {prio}{label(row)}{row['title']}{due}")
        if total_open > len(open_tasks):
            print(f"- ... ve +{total_open - len(open_tasks)} görev daha")

    print("")
    print(f"## Son Notlar ({len(recent_notes)})")
    if not recent_notes:
        print("- Kayıtlı not yok.")
    else:
        for row in recent_notes:
            print(f"- #{row['id']} [{row['tag']}] {label(row)}{row['title']}")

    print("")
    print(f"## Bütçe Özeti ({month})")
    active_total = 0.0
    active_count = 0
    other_totals: list[tuple[str, float, int]] = []
    for row in currency_rows:
        if row["currency"] == currency:
            active_total = float(row["total"])
            active_count = int(row["cnt"])
        else:
            other_totals.append((str(row["currency"]), float(row["total"]), int(row["cnt"])))

    print(f"- Harcanan ({currency}) : {active_total:.2f} {currency} ({active_count} kayıt)")
    if cap:
        print(f"- Aylık limit        : {cap:.2f} {currency}")
        print(f"- Kalan              : {cap - active_total:.2f} {currency}")
    else:
        print("- Aylık limit belirlenmedi.")
    for cur_code, total_val, cnt_val in other_totals:
        print(f"- Diğer ({cur_code})       : {total_val:.2f} {cur_code} ({cnt_val} kayıt)")
    conn.close()
    return 0


def label(row: sqlite3.Row) -> str:
    return f"[{row['project']}] " if row["project"] else ""


def cmd_project(args: argparse.Namespace) -> int:
    name = args.name.strip()
    if not name:
        raise ValueError("Proje adı boş olamaz.")
    conn = get_conn()
    tasks = conn.execute(
        """SELECT * FROM tasks WHERE project = ? ORDER BY done,
           CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
           due_date = '', due_date, id""", (name,)
    ).fetchall()
    notes = conn.execute(
        "SELECT * FROM notes WHERE project = ? ORDER BY id DESC LIMIT 5", (name,)
    ).fetchall()
    conn.close()
    print(f"# {name}")
    if not tasks and not notes:
        print("Bu proje için kayıt bulunamadı.")
        return 0
    for task in tasks:
        mark = "x" if task["done"] else " "
        print(f"[{mark}] #{task['id']} {task['title']} ({task['priority']}) {task['due_date']}")
    for note in notes:
        print(f"- {note['created_at']} [{note['tag']}] {note['title']} {note['body']}")
    return 0


def cmd_task(args: argparse.Namespace) -> int:
    conn = get_conn()
    action = args.task_action

    if action == "add":
        due = validate_date(args.due or "")
        title = args.title.strip()
        if not title:
            raise ValueError("Görev başlığı boş olamaz.")
        prio = args.priority if args.priority in VALID_PRIORITIES else "normal"
        cur = conn.execute(
            "INSERT INTO tasks (title, due_date, priority, created_at, project) VALUES (?, ?, ?, ?, ?)",
            (title, due, prio, now_iso(), args.project.strip()),
        )
        conn.commit()
        print(f"[OK] Görev eklendi (#{cur.lastrowid}): {title}")
    elif action == "list":
        if args.all:
            rows = conn.execute("SELECT * FROM tasks ORDER BY done ASC, id ASC").fetchall()
        else:
            rows = conn.execute("SELECT * FROM tasks WHERE done = 0 ORDER BY id ASC").fetchall()
        if not rows:
            print("Görev bulunamadı.")
        else:
            for r in rows:
                mark = "x" if r["done"] else " "
                due = f" | son: {r['due_date']}" if r["due_date"] else ""
                print(f"[{mark}] #{r['id']} ({r['priority']}) {label(r)}{r['title']}{due}")
    elif action == "done":
        cur = conn.execute(
            "UPDATE tasks SET done = 1, completed_at = ? WHERE id = ?",
            (now_iso(), args.id),
        )
        conn.commit()
        if cur.rowcount == 0:
            print(f"[WARN] Görev bulunamadı: #{args.id}", file=sys.stderr)
            conn.close()
            return 1
        print(f"[OK] Görev tamamlandı: #{args.id}")
    elif action == "remove":
        cur = conn.execute("DELETE FROM tasks WHERE id = ?", (args.id,))
        conn.commit()
        if cur.rowcount == 0:
            print(f"[WARN] Görev bulunamadı: #{args.id}", file=sys.stderr)
            conn.close()
            return 1
        print(f"[OK] Görev silindi: #{args.id}")

    conn.close()
    return 0


def cmd_note(args: argparse.Namespace) -> int:
    conn = get_conn()
    action = args.note_action

    if action == "add":
        title = args.title.strip()
        if not title:
            raise ValueError("Not başlığı boş olamaz.")
        cur = conn.execute(
            "INSERT INTO notes (title, body, tag, created_at, project) VALUES (?, ?, ?, ?, ?)",
            (title, args.body or "", args.tag or "genel", now_iso(), args.project.strip()),
        )
        conn.commit()
        print(f"[OK] Not kaydedildi (#{cur.lastrowid}): {title}")
    elif action == "list":
        if args.tag:
            rows = conn.execute(
                "SELECT * FROM notes WHERE tag = ? ORDER BY id DESC", (args.tag,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM notes ORDER BY id DESC").fetchall()
        if not rows:
            print("Not bulunamadı.")
        else:
            for r in rows:
                body_preview = f" — {r['body']}" if r["body"] else ""
                print(f"#{r['id']} [{r['tag']}] {label(r)}{r['title']}{body_preview}")
    elif action == "search":
        pattern = f"%{args.query}%"
        rows = conn.execute(
            "SELECT * FROM notes WHERE title LIKE ? OR body LIKE ? OR tag LIKE ? ORDER BY id DESC",
            (pattern, pattern, pattern),
        ).fetchall()
        if not rows:
            print(f"'{args.query}' ile eşleşen not bulunamadı.")
        else:
            for r in rows:
                body_preview = f" — {r['body']}" if r["body"] else ""
                print(f"#{r['id']} [{r['tag']}] {label(r)}{r['title']}{body_preview}")
    elif action == "remove":
        cur = conn.execute("DELETE FROM notes WHERE id = ?", (args.id,))
        conn.commit()
        if cur.rowcount == 0:
            print(f"[WARN] Not bulunamadı: #{args.id}", file=sys.stderr)
            conn.close()
            return 1
        print(f"[OK] Not silindi: #{args.id}")

    conn.close()
    return 0


def cmd_budget(args: argparse.Namespace) -> int:
    conn = get_conn()
    action = args.budget_action
    active_currency = get_setting(conn, "currency", DEFAULT_CURRENCY)

    if action == "add":
        amount = validate_amount(args.amount, allow_zero=False)
        month = validate_month(args.month) if args.month else current_month()
        rec_currency = (args.currency or active_currency).strip().upper()
        cur = conn.execute(
            "INSERT INTO expenses (month, amount, currency, category, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (month, amount, rec_currency, args.category.strip(), args.note or "", now_iso()),
        )
        conn.commit()
        print(f"[OK] Harcama eklendi (#{cur.lastrowid}): {amount:.2f} {rec_currency} ({args.category})")
    elif action == "cap":
        amount = validate_amount(args.amount, allow_zero=True)
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('monthly_cap', ?)",
            (str(amount),),
        )
        if args.currency:
            active_currency = args.currency.strip().upper()
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES ('currency', ?)",
                (active_currency,),
            )
        conn.commit()
        print(f"[OK] Aylık limit güncellendi: {amount:.2f} {active_currency}")
    elif action == "status":
        month = validate_month(args.month) if args.month else current_month()
        cap = float(get_setting(conn, "monthly_cap", str(DEFAULT_MONTHLY_CAP)))
        rows = conn.execute(
            """
            SELECT currency, category, SUM(amount) AS subtotal
            FROM expenses
            WHERE month = ?
            GROUP BY currency, category
            ORDER BY currency ASC, subtotal DESC
            """,
            (month,),
        ).fetchall()
        active_total = sum(float(r["subtotal"]) for r in rows if r["currency"] == active_currency)
        print(f"Bütçe Durumu ({month})")
        print(f"- Toplam harcama ({active_currency}) : {active_total:.2f} {active_currency}")
        if cap:
            print(f"- Aylık limit          : {cap:.2f} {active_currency}")
            print(f"- Kalan                : {cap - active_total:.2f} {active_currency}")
        else:
            print("- Aylık limit belirlenmedi.")
        if rows:
            print("- Kategori dağılımı:")
            for r in rows:
                print(f"  * {r['category']} ({r['currency']}): {float(r['subtotal']):.2f} {r['currency']}")

    conn.close()
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    month = validate_month(args.month) if args.month else current_month()
    profile = luma_profile.load_profile()
    use_en = luma_profile.profile_exists() and str(profile.get("language", "tr")).lower() == "en"
    tools = profile.get("ai_tools") or []
    inbox_pending = luma_evolve.list_inbox(status="pending")
    prompts = luma_profile.starter_prompts(profile)

    conn = get_conn()
    today = dt.date.today().isoformat()

    open_tasks = conn.execute(
        """
        SELECT id, title, due_date, priority, project
        FROM tasks
        WHERE done = 0
        ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                 CASE WHEN due_date = '' THEN 1 ELSE 0 END,
                 due_date ASC, id ASC
        """
    ).fetchall()
    done_count = int(conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 1").fetchone()[0])
    note_count = conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    notes = conn.execute("SELECT id, title, body, tag, created_at, project FROM notes ORDER BY id DESC LIMIT 12").fetchall()
    currency = get_setting(conn, "currency", DEFAULT_CURRENCY)
    cap = float(get_setting(conn, "monthly_cap", str(DEFAULT_MONTHLY_CAP)))
    cat_rows = conn.execute(
        """
        SELECT category, currency, SUM(amount) AS subtotal
        FROM expenses
        WHERE month = ?
        GROUP BY category, currency
        ORDER BY subtotal DESC
        """,
        (month,),
    ).fetchall()
    conn.close()

    active_total = sum(float(r["subtotal"]) for r in cat_rows if r["currency"] == currency)
    pct = min(100.0, (active_total / cap * 100.0)) if cap > 0 else 0.0
    remaining = cap - active_total

    t_copy = {
        "lang": "en" if use_en else "tr",
        "title": "Luma Life — Personal Dashboard" if use_en else "Luma Life — Kişisel Pano",
        "sub": f"Local Summary • {today} • Month: {html.escape(month)}" if use_en else f"Yerel Özet • {today} • Ay: {html.escape(month)}",
        "theme_btn": "Toggle Theme" if use_en else "Tema Değiştir",
        "project_label": "Project" if use_en else "Proje",
        "all": "All" if use_en else "Tümü",
        "kpi_open": "Open Tasks" if use_en else "Açık Görevler",
        "kpi_done": "Completed" if use_en else "Tamamlanan Görev",
        "kpi_notes": "Notes" if use_en else "Kayıtlı Not",
        "kpi_budget": "Remaining Budget" if use_en else "Kalan Aylık Bütçe",
        "unlimited": "Unlimited" if use_en else "Limitsiz",
        "sec_tasks": "Open Tasks" if use_en else "Açık Görevler",
        "sec_notes": "Recent Notes · Latest 12" if use_en else "Son Notlar · En yeni 12 kayıt",
        "sec_budget": f"Monthly Budget ({html.escape(month)})" if use_en else f"Aylık Bütçe ({html.escape(month)})",
        "spent": "Spent" if use_en else "Harcanan",
        "no_limit": "No limit set" if use_en else "Limit belirlenmedi",
        "limit_prefix": "Limit" if use_en else "Limit",
        "no_tasks": "No open tasks. Nice!" if use_en else "Açık görev yok. Harika!",
        "no_notes": "No saved notes yet." if use_en else "Henüz kayıtlı not yok.",
        "no_exp": "No expenses recorded this month." if use_en else "Bu ay için harcama kaydı yok.",
        "due_prefix": "Due" if use_en else "Son",
        "count_suffix": "visible records. Totals above include all projects." if use_en else "görünür kayıt. Üstteki toplamlar tüm projeleri kapsar.",
        "sec_profile": "Profile & AI Tools" if use_en else "Profil & AI Araçları",
        "sec_inbox": f"Upgrade Inbox ({len(inbox_pending)})" if use_en else f"Geliştirme Kutusu ({len(inbox_pending)})",
        "sec_prompts": "Quick Start Prompts" if use_en else "Hızlı Başlangıç İstemleri",
        "no_inbox": "No pending proposals." if use_en else "Bekleyen geliştirme önerisi yok.",
        "no_tools": "No AI clients detected yet." if use_en else "Henüz algılanan AI aracı yok.",
        "lbl_domain": "Domain" if use_en else "Alan",
        "lbl_level": "Level" if use_en else "Seviye",
        "lbl_tone": "Tone" if use_en else "Üslup",
        "lbl_name": "Name" if use_en else "İsim",
        "ok_msg": f"[OK] Personal dashboard created:" if use_en else f"[OK] Kişisel pano oluşturuldu:",
    }

    projects = sorted({r["project"] for r in [*open_tasks, *notes] if r["project"]})
    options = "".join(f'<option>{html.escape(name)}</option>' for name in projects)
    priority_names = (
        {"high": "High", "normal": "Normal", "low": "Low"}
        if use_en
        else {"high": "Yüksek", "normal": "Normal", "low": "Düşük"}
    )
    task_items = []
    for t in open_tasks:
        prio = str(t["priority"])
        due_html = f'<span class="due">{t_copy["due_prefix"]}: {html.escape(str(t["due_date"]))}</span>' if t["due_date"] else ""
        task_items.append(
            f'<li class="item" data-project="{html.escape(t["project"])}"><span class="badge prio-{html.escape(prio)}">{priority_names.get(prio, "Normal")}</span>'
            f'<span class="title">#{t["id"]} {html.escape(label(t) + t["title"])}</span>{due_html}</li>'
        )
    tasks_html = "\n".join(task_items) if task_items else f'<li class="empty">{t_copy["no_tasks"]}</li>'

    note_items = []
    for n in notes:
        body_html = f'<p class="note-body">{html.escape(str(n["body"]))}</p>' if n["body"] else ""
        note_items.append(
            f'<div class="note-card" data-project="{html.escape(n["project"])}"><div class="note-head"><span class="tag">{html.escape(str(n["tag"]))}</span>'
            f'<strong>{html.escape(label(n) + n["title"])}</strong></div>{body_html}</div>'
        )
    notes_html = "\n".join(note_items) if note_items else f'<p class="empty">{t_copy["no_notes"]}</p>'

    cat_items = []
    for r in cat_rows:
        amt = float(r["subtotal"])
        cur = str(r["currency"])
        bar_w = min(100.0, (amt / active_total * 100.0)) if (cur == currency and active_total > 0) else 0.0
        cat_items.append(
            f'<div class="cat-row"><div class="cat-meta"><span>{html.escape(str(r["category"]))}</span>'
            f'<span>{amt:.2f} {html.escape(cur)}</span></div>'
            f'<div class="bar-bg"><div class="bar-fill" style="width:{bar_w:.1f}%"></div></div></div>'
        )
    cats_html = "\n".join(cat_items) if cat_items else f'<p class="empty">{t_copy["no_exp"]}</p>'

    tools_html = (
        "".join(f'<span class="pill">{html.escape(str(tool))}</span>' for tool in tools)
        if tools
        else f'<span class="empty">{t_copy["no_tools"]}</span>'
    )
    inbox_html = (
        "\n".join(
            f'<li class="item"><span class="badge prio-normal">{html.escape(str(item.get("kind", "skill")))}</span>'
            f'<span class="title"><strong>{html.escape(str(item.get("title", "")))}</strong>'
            f'<div class="sub">{html.escape(str(item.get("summary", "")))}</div></span></li>'
            for item in inbox_pending[:5]
        )
        if inbox_pending
        else f'<li class="empty">{t_copy["no_inbox"]}</li>'
    )
    prompts_html = "\n".join(
        f'<li class="prompt-item" role="button" tabindex="0" data-prompt="{html.escape(p)}" '
        f'title="Click to copy">{html.escape(p)}</li>'
        for p in prompts[:3]
    )

    profile_name = html.escape(str(profile.get("name") or "—"))
    profile_domain = html.escape(str(profile.get("domain") or "general"))
    profile_level = html.escape(str(profile.get("skill_level") or "beginner"))
    profile_tone = html.escape(str(profile.get("tone") or "plain"))

    page = f"""<!DOCTYPE html>
<!-- way_of_avci · made by avci (avcomr) alongside Orbit · gift for all beloved users -->
<html lang="{t_copy['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline';">
<title>{t_copy['title']} ({today})</title>
<style>
  :root {{
    --bg: #0f172a; --card: #1e293b; --text: #f8fafc; --muted: #94a3b8;
    --border: #334155; --accent: #38bdf8; --ok: #34d399; --warn: #fbbf24; --high: #fb7185;
  }}
  body.light {{
    --bg: #f8fafc; --card: #ffffff; --text: #0f172a; --muted: #475569;
    --border: #e2e8f0; --accent: #0284c7; --ok: #059669; --warn: #d97706; --high: #e11d48;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--text); padding: 28px 20px; line-height: 1.5;
  }}
  .wrap {{ max-width: 1040px; margin: 0 auto; }}
  header {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 24px; }}
  h1 {{ margin: 0; font-size: 1.6rem; letter-spacing: -0.02em; }}
  .sub {{ color: var(--muted); font-size: 0.92rem; }}
  button.theme-btn {{
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 8px 14px; cursor: pointer; font-weight: 600;
  }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 22px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 16px; }}
  .kpi-label {{ color: var(--muted); font-size: 0.85rem; }}
  .kpi-val {{ font-size: 1.55rem; font-weight: 700; margin-top: 4px; }}
  .grid {{ display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 18px; }}
  @media (max-width: 820px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px; margin-bottom: 18px; }}
  summary {{ cursor:pointer; padding:10px 0; }}
  .card h2 {{ margin: 0 0 14px; font-size: 1.08rem; }}
  ul.list {{ list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 10px; }}
  li.item {{ display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 10px; border: 1px solid var(--border); }}
  .prompt-item {{ padding: 10px 12px; border-radius: 10px; border: 1px dashed var(--border); font-size: 0.9rem; color: var(--text); cursor: pointer; transition: border-color 0.2s ease; }}
  .prompt-item:hover, .prompt-item:focus {{ border-color: var(--accent); outline: none; }}
  .prompt-item.copied {{ border-color: var(--ok); color: var(--ok); }}
  .title {{ flex: 1; }}
  .due {{ color: var(--muted); font-size: 0.82rem; white-space: nowrap; }}
  .badge {{ font-size: 0.72rem; text-transform: uppercase; font-weight: 700; padding: 3px 8px; border-radius: 999px; }}
  .pill {{ display: inline-block; font-size: 0.78rem; padding: 3px 10px; border-radius: 999px; border: 1px solid var(--border); margin: 2px 6px 2px 0; color: var(--accent); }}
  .meta-row {{ display: flex; flex-wrap: wrap; gap: 10px 16px; font-size: 0.88rem; color: var(--muted); margin-bottom: 10px; }}
  .meta-row strong {{ color: var(--text); }}
  .prio-high {{ background: rgba(251,113,133,0.18); color: var(--high); }}
  .prio-normal {{ background: rgba(56,189,248,0.18); color: var(--accent); }}
  .prio-low {{ background: rgba(148,163,184,0.18); color: var(--muted); }}
  .bar-bg {{ width: 100%; height: 9px; background: var(--border); border-radius: 999px; overflow: hidden; margin-top: 6px; }}
  .bar-fill {{ height: 100%; background: var(--accent); border-radius: 999px; }}
  .bar-fill.over {{ background: var(--high); }}
  .cat-row {{ margin-top: 12px; }}
  .cat-meta {{ display: flex; justify-content: space-between; font-size: 0.9rem; }}
  .notes-grid {{ display: grid; gap: 10px; }}
  .note-card {{ padding: 12px; border-radius: 10px; border: 1px solid var(--border); }}
  .note-head {{ display: flex; align-items: center; gap: 8px; }}
  .tag {{ font-size: 0.75rem; background: rgba(52,211,153,0.16); color: var(--ok); padding: 2px 8px; border-radius: 999px; }}
  .note-body {{ margin: 6px 0 0; color: var(--muted); font-size: 0.9rem; }}
  .empty {{ color: var(--muted); font-style: italic; }}
  .origin-toast {{
    position: fixed; right: 20px; bottom: 20px; max-width: 360px; padding: 14px 16px;
    background: var(--card); color: var(--text); border: 1px solid var(--accent);
    border-radius: 12px; font-size: 0.85rem; box-shadow: 0 12px 30px rgba(0,0,0,0.35);
    opacity: 0; pointer-events: none; transition: opacity 0.25s ease; z-index: 99;
  }}
  .origin-toast.show {{ opacity: 1; }}
  select {{ font: inherit; background: var(--card); color: var(--text); padding: 7px; border: 1px solid var(--border); border-radius: 8px; max-width: 75%; margin: 0 10px 18px; }}
  li.item, .note-head, .cat-meta {{ flex-wrap: wrap; gap: 8px; }}
  .grid > div, .card, .title {{ min-width: 0; overflow-wrap: anywhere; }}
  [hidden] {{ display: none !important; }}
  @media(max-width:520px) {{ .kpis {{ grid-template-columns: 1fr 1fr; }} .kpi-val {{ font-size:1.1rem; }} .kpi {{ padding:10px; }} }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>{t_copy['title']}</h1>
      <div class="sub">{t_copy['sub']}</div>
    </div>
    <button class="theme-btn" onclick="toggleTheme()">{t_copy['theme_btn']}</button>
  </header>

  {core_panel()}
  <label>{t_copy['project_label']} <select id="project"><option value="">{t_copy['all']}</option>{options}</select></label>
  <span class="sub" id="count" aria-live="polite"></span>
  <section class="kpis">
    <div class="kpi"><div class="kpi-label">{t_copy['kpi_open']}</div><div class="kpi-val">{len(open_tasks)}</div></div>
    <div class="kpi"><div class="kpi-label">{t_copy['kpi_done']}</div><div class="kpi-val">{done_count}</div></div>
    <div class="kpi"><div class="kpi-label">{t_copy['kpi_notes']}</div><div class="kpi-val">{note_count}</div></div>
    <div class="kpi"><div class="kpi-label">{t_copy['kpi_budget']}</div><div class="kpi-val">{f"{remaining:.2f} {html.escape(currency)}" if cap else t_copy['unlimited']}</div></div>
  </section>

  <div class="grid">
    <div>
      <section class="card">
        <h2>{t_copy['sec_tasks']}</h2>
        <ul class="list">{tasks_html}</ul>
      </section>
      <section class="card">
        <h2>{t_copy['sec_notes']}</h2>
        <div class="notes-grid">{notes_html}</div>
      </section>
      <section class="card">
        <h2>{t_copy['sec_prompts']}</h2>
        <ul class="list">{prompts_html}</ul>
      </section>
    </div>
    <div>
      <section class="card">
        <h2>{t_copy['sec_budget']}</h2>
        <div class="cat-meta">
          <span>{t_copy['spent']}: <strong>{active_total:.2f} {html.escape(currency)}</strong></span>
          <span>{f"{t_copy['limit_prefix']} {cap:.2f} {html.escape(currency)}" if cap else t_copy['no_limit']}</span>
        </div>
        <div class="bar-bg"><div class="bar-fill {'over' if cap and active_total > cap else ''}" style="width:{pct:.1f}%"></div></div>
        <div style="margin-top:16px">{cats_html}</div>
      </section>
      <section class="card">
        <h2>{t_copy['sec_profile']}</h2>
        <div class="meta-row">
          <span>{t_copy['lbl_name']}: <strong>{profile_name}</strong></span>
          <span>{t_copy['lbl_domain']}: <strong>{profile_domain}</strong></span>
          <span>{t_copy['lbl_level']}: <strong>{profile_level}</strong></span>
          <span>{t_copy['lbl_tone']}: <strong>{profile_tone}</strong></span>
        </div>
        <div>{tools_html}</div>
      </section>
      <section class="card">
        <h2>{t_copy['sec_inbox']}</h2>
        <ul class="list">{inbox_html}</ul>
      </section>
    </div>
  </div>
</div>
<div id="origin-toast" class="origin-toast" role="status" aria-live="polite">
  way_of_avci — made by avci (avcomr) alongside Orbit.<br>A gift for all beloved users.
</div>
<script>
  const project = document.querySelector('#project');
  project.onchange = () => {{
    let count = 0;
    document.querySelectorAll('[data-project]').forEach(el => {{
      el.hidden = Boolean(project.value && el.dataset.project !== project.value);
      if (!el.hidden) count++;
    }});
    document.querySelector('#count').textContent = project.value ? count + ' {t_copy["count_suffix"]}' : '';
  }};
  if (localStorage.getItem('luma_theme') === 'light') document.body.classList.add('light');
  function toggleTheme() {{
    document.body.classList.toggle('light');
    localStorage.setItem('luma_theme', document.body.classList.contains('light') ? 'light' : 'dark');
  }}
  const copiedLabel = {json.dumps("Copied!" if use_en else "Kopyalandı!")};
  document.querySelectorAll('.prompt-item').forEach(el => {{
    const copyPrompt = () => {{
      const text = el.dataset.prompt || '';
      if (!text) return;
      const done = () => {{
        el.textContent = copiedLabel + ' — ' + text;
        el.classList.add('copied');
        setTimeout(() => {{ el.textContent = text; el.classList.remove('copied'); }}, 1600);
      }};
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).then(done).catch(done);
      }} else {{
        const ta = document.createElement('textarea');
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try {{ document.execCommand('copy'); }} catch (e) {{}}
        document.body.removeChild(ta);
        done();
      }}
    }};
    el.addEventListener('click', copyPrompt);
    el.addEventListener('keydown', (ev) => {{
      if (ev.key === 'Enter' || ev.key === ' ') {{ ev.preventDefault(); copyPrompt(); }}
    }});
  }});
  console.debug("way_of_avci · avci (avcomr) & Orbit");
  (() => {{
    let buf = '';
    const target = 'avci';
    const toast = document.getElementById('origin-toast');
    document.addEventListener('keydown', (ev) => {{
      const tag = (ev.target && ev.target.tagName) || '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      buf = (buf + (ev.key || '').toLowerCase()).slice(-target.length);
      if (buf === target && toast) {{
        toast.classList.add('show');
        setTimeout(() => toast.classList.remove('show'), 4000);
        buf = '';
      }}
    }});
  }})();
</script>
</body>
</html>
"""

    out_path = Path(args.output).expanduser() if args.output else (state_dir() / "dashboard.html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8")
    print(f"{t_copy['ok_msg']} {out_path}")
    if not args.no_open:
        webbrowser.open(out_path.resolve().as_uri())
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    if args.non_interactive:
        profile = luma_profile.init_profile(
            name=args.name or "",
            language=args.lang or "",
            skill_level=args.level or "beginner",
            domain=args.domain or "general",
            tone=args.tone or "plain",
            currency=args.currency or "TRY",
        )
    else:
        print("Luma Profile Setup (press Enter to keep default)")
        name = args.name if args.name is not None else input("Name [optional]: ").strip()
        default_lang = args.lang or luma_profile.detect_system_language()
        lang = input(f"Language (tr/en) [{default_lang}]: ").strip() or default_lang
        level = args.level or (input("Skill level (beginner/learner/pro) [beginner]: ").strip() or "beginner")
        domain = args.domain or (input("Domain (e.g. general, software, game-dev, biochemistry, journalism) [general]: ").strip() or "general")
        tone = args.tone or (input("Tone (plain/concise/detailed) [plain]: ").strip() or "plain")
        currency = args.currency or (input("Currency (TRY/USD/EUR) [TRY]: ").strip() or "TRY")
        profile = luma_profile.init_profile(
            name=name,
            language=lang,
            skill_level=level,
            domain=domain,
            tone=tone,
            currency=currency,
        )
    print(f"[OK] Profile saved: {luma_profile.profile_path()}")
    print(luma_profile.format_profile_summary(profile), end="")
    return 0


def cmd_profile(args: argparse.Namespace) -> int:
    action = args.profile_action
    if action == "show":
        profile = luma_profile.load_profile()
        print(luma_profile.format_profile_summary(profile), end="")
        return 0
    if action == "set":
        profile = luma_profile.set_field(args.key, args.value)
        print(f"[OK] Updated '{args.key}' -> '{profile.get(args.key)}'")
        return 0
    if action == "learn":
        profile = luma_profile.add_learned_preference(args.rule)
        print(f"[OK] Preference learned ({len(profile.get('learned_preferences', []))} total).")
        return 0
    if action == "reset":
        luma_profile.reset_profile()
        print("[OK] Profile reset.")
        return 0
    raise ValueError(f"Unknown profile action: {action}")


def cmd_evolve(args: argparse.Namespace) -> int:
    action = args.evolve_action
    if action == "analyze":
        created = luma_evolve.analyze_and_propose(luma_profile.load_profile(), db_path())
        if not created:
            print("[OK] No new tailored proposals right now (everything relevant is already in inbox).")
            return 0
        print(f"[OK] Added {len(created)} tailored proposal(s) to inbox:")
        for item in created:
            print(f"  - {item['id']} ({item['kind']} · {item['domain']}) — {item['title']}")
        return 0
    if action == "inbox":
        items = luma_evolve.list_inbox(status=args.status or None)
        if not items:
            print("Upgrade inbox is empty.")
            return 0
        for item in items:
            print(
                f"[{item.get('status')}] {item.get('id')} ({item.get('kind')} · {item.get('domain')}) "
                f"— {item.get('title')}"
            )
            if item.get("summary"):
                print(f"    {item['summary']}")
        return 0
    if action == "propose":
        proposal = luma_evolve.propose_upgrade(
            title=args.title,
            domain=args.domain,
            kind=args.kind,
            summary=args.summary,
            body=args.body,
            rationale=args.rationale or "",
            slug=args.slug or "",
        )
        print(f"[OK] Proposal added to inbox: {proposal['id']}")
        return 0
    if action == "apply":
        result = luma_evolve.apply_proposal(args.id)
        print(f"[OK] Applied proposal: {args.id}")
        print(f"     Target   : {result['target']}")
        print(f"     Snapshot : {result['snapshot']['id']}")
        if result.get("linked_to"):
            print(f"     Linked   : {', '.join(result['linked_to'])}")
        return 0
    if action == "reject":
        luma_evolve.reject_proposal(args.id)
        print(f"[OK] Rejected proposal: {args.id}")
        return 0
    if action == "rollback":
        result = luma_evolve.rollback_snapshot(args.snapshot_id)
        print(f"[OK] Rolled back snapshot: {result['snapshot_id']} ({result['restored_entries']} entries)")
        return 0
    raise ValueError(f"Unknown evolve action: {action}")


def cmd_backup(args: argparse.Namespace) -> int:
    snapshot = luma_evolve.create_snapshot("manual")
    if args.output:
        dest = Path(args.output).expanduser()
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(snapshot["path"], dest)
        print(f"[OK] Backup saved: {dest}")
    else:
        print(f"[OK] Backup saved: {snapshot['path']}")
    print(f"     Snapshot ID : {snapshot['id']}")
    return 0


def cmd_memory(args: argparse.Namespace) -> int:
    action = args.mem_action
    if action == "add":
        res = luma_memory.store_memory(
            title=args.title,
            content=args.content,
            kind=args.kind,
            project=args.project or "",
            tags=args.tags or "",
            importance=args.importance,
            source=args.source or "cli",
            signature=args.signature or "",
        )
        m = res["memory"]
        state = "deduplicated" if res.get("deduplicated") else "stored"
        print(f"[OK] Memory #{m['id']} ({state}, {m['kind']}): {m['title']}")
        return 0
    if action in ("search", "list"):
        q = args.query if action == "search" else ""
        res = luma_memory.search_memories(q, project=args.project or "", kind=args.kind or "", limit=args.limit)
        print(f"Memory results ({res['search_mode']}): {len(res['results'])}")
        for m in res["results"]:
            proj = f"[{m['project']}] " if m["project"] else ""
            print(f"- #{m['id']} ({m['kind']}, imp={m['importance']}) {proj}{m['title']} — {m['content']}")
        return 0
    if action == "archive":
        luma_memory.archive_memory(args.id)
        print(f"[OK] Archived memory #{args.id}")
        return 0
    raise ValueError(f"Unknown memory action: {action}")


def cmd_bootstrap(args: argparse.Namespace) -> int:
    pending = len(luma_evolve.list_inbox(status="pending"))
    ctx = luma_memory.bootstrap_context(
        project=args.project or "",
        since_revision=args.since_revision,
        profile=luma_profile.load_profile(),
        pending_upgrades_count=pending,
    )
    print(json.dumps(ctx, indent=2, ensure_ascii=False))
    return 0


def cmd_handoff(args: argparse.Namespace) -> int:
    action = args.ho_action
    if action == "create":
        res = luma_vault.create_handoff(
            title=args.title,
            project=args.project or "",
            done_summary=args.done or "",
            next_steps=args.next or "",
            blockers=args.blockers or "",
            decisions=args.decisions or "",
            touched_files=args.files or "",
        )
        h = res["handoff"]
        print(f"[OK] Handoff #{h['id']} saved: {h['title']}")
        if res.get("vault_note"):
            print(f"     Vault note: {res['vault_note']['rel_path']}")
        return 0
    if action == "latest":
        h = luma_vault.latest_handoff(args.project or "")
        if not h:
            print("No handoff notes yet.")
            return 0
        print(f"# {h['title']} (project={h['project'] or '—'}, {h['created_at']})")
        print(f"- Done     : {h['done_summary'] or '—'}")
        print(f"- Next     : {h['next_steps'] or '—'}")
        print(f"- Blockers : {h['blockers'] or 'None'}")
        return 0
    if action == "list":
        items = luma_vault.list_handoffs(project=args.project or "", limit=args.limit)
        if not items:
            print("No handoff notes yet.")
            return 0
        for h in items:
            print(f"#{h['id']} [{h['project'] or 'general'}] {h['title']} ({h['created_at']})")
        return 0
    raise ValueError(f"Unknown handoff action: {action}")


def cmd_vault(args: argparse.Namespace) -> int:
    action = args.vault_action
    if action == "add":
        tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
        note = luma_vault.upsert_vault_note(
            title=args.title,
            body=args.body,
            folder=args.folder or "",
            tags=tags,
            project=args.project or "",
        )
        print(f"[OK] Vault note saved: {note['rel_path']}")
        return 0
    if action == "read":
        note = luma_vault.read_vault_note(args.ref)
        print(json.dumps(note, indent=2, ensure_ascii=False))
        return 0
    if action == "list":
        notes = luma_vault.list_vault_notes(query=args.query or "", tag=args.tag or "")
        if not notes:
            print("Vault is empty.")
            return 0
        for n in notes:
            print(f"- {n['rel_path']} | {n['title']} (links={len(n['links'])}, backlinks={n['backlink_count']})")
        return 0
    if action == "backlinks":
        note = luma_vault.read_vault_note(args.ref)
        bls = note.get("backlinks") or []
        if not bls:
            print("No backlinks.")
            return 0
        for b in bls:
            print(f"- {b['rel_path']} ({b['title']})")
        return 0
    if action == "graph":
        print(json.dumps(luma_vault.build_graph(), indent=2, ensure_ascii=False))
        return 0
    if action == "sync":
        res = luma_vault.sync_plans_to_vault()
        print(f"[OK] Synced {res['synced_count']} plan(s) to {res['vault_path']}")
        return 0
    raise ValueError(f"Unknown vault action: {action}")


def cmd_pulse(args: argparse.Namespace) -> int:
    action = args.pulse_action
    if action == "close":
        res = luma_vault.pulse_close(
            project=args.project or "",
            title=args.title or "",
            blockers=args.blockers or "",
            next_steps=args.next or "",
            sync_plans=not args.no_sync,
        )
        h = res["handoff"]
        cnt = res["summary_counts"]
        print(f"[OK] Pulse closed — Handoff #{h['id']}: {h['title']}")
        print(
            f"     Aggregated: tasks={cnt['completed_tasks']} | plans={cnt['active_plans']} | memories={cnt['recent_memories']} | gate={'yes' if cnt['has_gate_receipt'] else 'no'}"
        )
        if res.get("vault_note"):
            print(f"     Vault note: {res['vault_note']['rel_path']}")
        if not args.no_sync:
            print(f"     Plans synced: {res['synced_plans']['synced_count']}")
        return 0
    if action == "open":
        res = luma_vault.pulse_open(project=args.project or "", profile=luma_profile.load_profile())
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(res["eco_prompt"])
        return 0
    if action == "weekly":
        import luma_friction

        res = luma_friction.weekly_rd(
            project=args.project or "",
            auto_apply_safe=bool(args.auto_apply),
        )
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(f"[OK] Weekly R&D — {res['week']} ({res['domain']})")
            print(f"     {res['coach_summary']}")
            print(f"     Vault note: {res['vault_rel_path']}")
            if res["auto_applied"]:
                print(f"     Auto-applied: {', '.join(res['auto_applied'])}")
        return 0
    raise ValueError(f"Unknown pulse action: {action}")


def cmd_friction(args: argparse.Namespace) -> int:
    import luma_friction

    action = args.friction_action
    if action == "add":
        res = luma_friction.log_friction(
            project=args.project or "",
            fingerprint=args.fingerprint,
            session_id=args.session_id,
            tool=args.tool or "luma",
            summary=args.summary or "",
            minutes_lost=args.minutes,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False) if args.json else f"[OK] Friction logged ({res['session_count']} session(s)): {res['fingerprint']}")
        return 0
    if action == "list":
        items = (
            luma_friction.list_candidates(min_sessions=2, project=args.project or "")
            if args.candidates
            else luma_friction.list_events(project=args.project or "")
        )
        if args.json:
            print(json.dumps(items, indent=2, ensure_ascii=False))
            return 0
        if not items:
            print("No friction records found.")
            return 0
        for it in items:
            if args.candidates:
                print(f"- [{it['status']}] {it['project'] or 'global'} / {it['fingerprint']} ({it['session_count']} sessions, {it['total_minutes_lost']} min)")
            else:
                print(f"- {it['occurred_at'][:16]} {it['project'] or 'global'} / {it['fingerprint']} [sess={it['session_id']}]")
        return 0
    if action == "resolve":
        res = luma_friction.resolve_friction(
            project=args.project or "",
            fingerprint=args.fingerprint,
            decision=args.decision,
            review_days=args.review_days,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False) if args.json else f"[OK] Resolved: {res['fingerprint']} (review {res['review_at'][:10]})")
        return 0
    if action == "verify":
        res = luma_friction.verify_improvements()
        print(json.dumps(res, indent=2, ensure_ascii=False) if args.json else f"[OK] Verified={len(res['verified'])}, Reopened={len(res['reopened'])}")
        return 0
    raise ValueError(f"Unknown friction action: {action}")


def cmd_pack(args: argparse.Namespace) -> int:
    import luma_pack

    action = args.pack_action
    if action == "export":
        res = luma_pack.export_pack(
            args.name,
            output_path=args.output or "",
            description=args.description or "",
        )
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif res.get("ok"):
            print(f"[OK] Pack exported: {res['output_path']} ({res['file_count']} files, gate={res['gate_score']}/100)")
        else:
            print(f"[BLOCK] {res.get('code')}: {res.get('error')}", file=sys.stderr)
        return 0 if res.get("ok") else 2
    if action == "import":
        res = luma_pack.import_pack(args.zip_path, apply=bool(args.apply))
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif res.get("ok"):
            if res["mode"] == "dry-run":
                print(f"[OK] Pack verified (dry-run): {len(res['files'])} files, gate={res['gate_score']}/100")
            else:
                print(f"[OK] Pack installed: {len(res['installed_files'])} files, gate={res['gate_score']}/100")
        else:
            print(f"[BLOCK] {res.get('code')}: {res.get('error')}", file=sys.stderr)
        return 0 if res.get("ok") else 2
    raise ValueError(f"Unknown pack action: {action}")


def cmd_mcp_config(_args: argparse.Namespace) -> int:
    mcp_script = str((Path(__file__).resolve().parent / "luma_mcp.py").resolve())
    cfg = {"mcpServers": {"luma": {"command": "python3", "args": [mcp_script]}}}
    print(json.dumps(cfg, indent=2))
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    action = args.plan_action
    if action == "create":
        plan = luma_plans.create_plan(
            title=args.title,
            project=args.project or "",
            kind=args.kind or "",
            summary=args.summary or "",
            with_defaults=not args.blank,
        )
        print(f"[OK] Created {plan['kind']} plan #{plan['id']}: {plan['title']} (project={plan['project']})")
        for m in plan["milestones"]:
            print(f"     - {m['code']} {m['title']}")
        return 0
    if action == "list":
        plans = luma_plans.list_plans(project=args.project or "", status=args.status or "")
        if not plans:
            print("No plans found.")
            return 0
        for p in plans:
            prog = p["progress"]
            print(f"#{p['id']} [{p['kind']}] ({prog['done']}/{prog['total']}) {p['title']} — project={p['project']}")
        return 0
    if action == "show":
        print(luma_plans.render_plan_markdown(args.id), end="")
        return 0
    if action == "section":
        plan = luma_plans.set_custom_section(args.id, args.heading, args.content)
        print(f"[OK] Updated section '{args.heading}' on plan #{plan['id']}")
        return 0
    if action == "milestone-add":
        m = luma_plans.add_milestone(
            args.plan_id,
            args.title,
            code=args.code or "",
            deliverable=args.deliverable or "",
            due_date=args.due or "",
        )
        print(f"[OK] Added milestone #{m['id']} ({m['code']}): {m['title']}")
        return 0
    if action == "milestone-status":
        m = luma_plans.set_milestone_status(args.milestone_id, args.status)
        print(f"[OK] Milestone #{m['id']} ({m['code']}) -> {m['status']}")
        return 0
    if action == "milestone-to-task":
        res = luma_plans.milestone_to_task(args.milestone_id)
        print(f"[OK] Created task #{res['task_id']}: {res['title']}")
        return 0
    if action == "export":
        md = luma_plans.render_plan_markdown(args.id)
        if args.output:
            out = Path(args.output).expanduser()
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(md, encoding="utf-8")
            print(f"[OK] Exported plan #{args.id} -> {out}")
        else:
            print(md, end="")
        return 0
    raise ValueError(f"Unknown plan action: {action}")


def cmd_restore(args: argparse.Namespace) -> int:
    target = args.target.strip()
    zip_path = Path(target).expanduser()
    if zip_path.suffix.lower() == ".zip" and zip_path.is_file():
        result = luma_evolve.restore_archive(zip_path)
        print(f"[OK] Restored backup from {zip_path} ({result['restored_entries']} entries)")
        return 0

    result = luma_evolve.rollback_snapshot(target)
    print(f"[OK] Restored snapshot {result['snapshot_id']} ({result['restored_entries']} entries)")
    return 0


def cmd_app(args: argparse.Namespace) -> int:
    import luma_server

    return int(luma_server.serve(port=args.port, open_browser=not args.no_open))


def cmd_doctor(_args: argparse.Namespace) -> int:
    conn = get_conn()
    tasks_cnt = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
    notes_cnt = conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    exp_cnt = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
    conn.close()
    print(f"[OK] Luma Life veritabanı hazır: {db_path()}")
    print(f"     Görevler: {tasks_cnt} | Notlar: {notes_cnt} | Harcamalar: {exp_cnt}")
    return 0


def cmd_weekly(args: argparse.Namespace) -> int:
    conn = get_conn()
    today = dt.date.today()
    week_ago = (today - dt.timedelta(days=6)).isoformat()
    iso_year, iso_week, _ = today.isocalendar()
    month = current_month()

    completed = conn.execute(
        "SELECT id, title, project, completed_at FROM tasks WHERE done = 1 AND completed_at >= ? ORDER BY completed_at DESC",
        (week_ago,),
    ).fetchall()
    overdue = conn.execute(
        "SELECT id, title, due_date, priority, project FROM tasks WHERE done = 0 AND due_date != '' AND due_date < ? ORDER BY due_date ASC",
        (today.isoformat(),),
    ).fetchall()
    upcoming = conn.execute(
        "SELECT id, title, due_date, priority, project FROM tasks WHERE done = 0 ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END, id ASC LIMIT 5"
    ).fetchall()
    currency = get_setting(conn, "currency", DEFAULT_CURRENCY)
    cap = float(get_setting(conn, "monthly_cap", str(DEFAULT_MONTHLY_CAP)))
    exp_rows = conn.execute(
        "SELECT currency, COALESCE(SUM(amount), 0) AS total FROM expenses WHERE month = ? GROUP BY currency",
        (month,),
    ).fetchall()
    conn.close()

    lines = [
        f"# Luma Haftalık Değerlendirme — {iso_year}-W{iso_week:02d} ({today.isoformat()})",
        "",
        f"## Son 7 Günde Tamamlananlar ({len(completed)})",
    ]
    if not completed:
        lines.append("- Son 7 günde tamamlanan görev yok.")
    else:
        for r in completed:
            lines.append(f"- #{r['id']} {label(r)}{r['title']}")

    lines.extend(["", f"## Geciken Görevler ({len(overdue)})"])
    if not overdue:
        lines.append("- Geciken görev yok.")
    else:
        for r in overdue:
            lines.append(f"- #{r['id']} [{r['priority']}] {label(r)}{r['title']} (son: {r['due_date']})")

    lines.extend(["", "## Önümüzdeki Öncelikler"])
    if not upcoming:
        lines.append("- Açık görev yok.")
    else:
        for r in upcoming:
            due = f" (son: {r['due_date']})" if r["due_date"] else ""
            lines.append(f"- #{r['id']} [{r['priority']}] {label(r)}{r['title']}{due}")

    lines.extend(["", f"## Aylık Harcama Özeti ({month})"])
    active_total = sum(float(r["total"]) for r in exp_rows if r["currency"] == currency)
    limit = f" / {cap:.2f}" if cap else ""
    lines.append(f"- Harcanan ({currency}): {active_total:.2f}{limit} {currency}")
    for r in exp_rows:
        if r["currency"] != currency:
            lines.append(f"- Diğer ({r['currency']}): {float(r['total']):.2f} {r['currency']}")

    report_text = "\n".join(lines) + "\n"
    print(report_text, end="")

    if args.save:
        rep_dir = state_dir() / "reports"
        rep_dir.mkdir(parents=True, exist_ok=True)
        out_path = rep_dir / f"weekly-{iso_year}-W{iso_week:02d}.md"
        out_path.write_text(report_text, encoding="utf-8")
        print(f"\n[OK] Rapor kaydedildi: {out_path}")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    conn = get_conn()
    payload = {
        "exported_at": now_iso(),
        "settings": {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings").fetchall()},
        "tasks": [dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY id ASC").fetchall()],
        "notes": [dict(r) for r in conn.execute("SELECT * FROM notes ORDER BY id ASC").fetchall()],
        "expenses": [dict(r) for r in conn.execute("SELECT * FROM expenses ORDER BY id ASC").fetchall()],
    }
    conn.close()

    if args.format == "json":
        content = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    else:
        lines = [f"# Luma Life Yedeği ({payload['exported_at']})", "", "## Görevler"]
        for t in payload["tasks"]:
            mark = "x" if t["done"] else " "
            lines.append(f"- [{mark}] #{t['id']} ({t['priority']}) {label(t)}{t['title']}")
        lines.extend(["", "## Notlar"])
        for n in payload["notes"]:
            body = f" — {n['body']}" if n["body"] else ""
            lines.append(f"- #{n['id']} [{n['tag']}] {label(n)}{n['title']}{body}")
        lines.extend(["", "## Harcamalar"])
        for e in payload["expenses"]:
            lines.append(f"- {e['month']} | {e['category']}: {float(e['amount']):.2f} {e['currency']} ({e['note']})")
        content = "\n".join(lines) + "\n"

    if args.output:
        out_path = Path(args.output).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")
        print(f"[OK] Yedek dışa aktarıldı: {out_path}")
    else:
        print(content, end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="luma-life", description="Luma Life kişisel asistan CLI")
    parser.add_argument("--origin", action="store_true", help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=False)

    p_init = sub.add_parser("init", help="Adaptive user profile setup")
    p_init.add_argument("--non-interactive", action="store_true", help="Use flags/defaults without prompting")
    p_init.add_argument("--name", default=None, help="Display name")
    p_init.add_argument("--lang", default=None, help="Language code (e.g. tr, en)")
    p_init.add_argument("--level", choices=luma_profile.VALID_LEVELS, default=None, help="Skill level")
    p_init.add_argument("--domain", default=None, help="Primary field or role")
    p_init.add_argument("--tone", choices=luma_profile.VALID_TONES, default=None, help="Response tone")
    p_init.add_argument("--currency", default=None, help="Default currency code")
    p_init.set_defaults(func=cmd_init)

    p_prof = sub.add_parser("profile", help="Manage adaptive local profile")
    pr_sub = p_prof.add_subparsers(dest="profile_action", required=True)
    pr_sub.add_parser("show", help="Show current profile")
    pr_set = pr_sub.add_parser("set", help="Update one profile field")
    pr_set.add_argument("key", choices=luma_profile.EDITABLE_FIELDS)
    pr_set.add_argument("value")
    pr_learn = pr_sub.add_parser("learn", help="Save a learned preference rule")
    pr_learn.add_argument("rule")
    pr_sub.add_parser("reset", help="Reset saved profile")
    p_prof.set_defaults(func=cmd_profile)

    p_ev = sub.add_parser("evolve", help="Safe personal R&D inbox and snapshots")
    ev_sub = p_ev.add_subparsers(dest="evolve_action", required=True)
    ev_sub.add_parser("analyze", help="Analyze local profile/tasks and stage tailored upgrades")
    ev_in = ev_sub.add_parser("inbox", help="List upgrade proposals")
    ev_in.add_argument("--status", choices=luma_evolve.VALID_STATUSES, default="")
    ev_pr = ev_sub.add_parser("propose", help="Add a validated proposal to the inbox")
    ev_pr.add_argument("--title", required=True)
    ev_pr.add_argument("--domain", default="general")
    ev_pr.add_argument("--kind", choices=luma_evolve.VALID_KINDS, required=True)
    ev_pr.add_argument("--summary", required=True)
    ev_pr.add_argument("--body", required=True)
    ev_pr.add_argument("--rationale", default="")
    ev_pr.add_argument("--slug", default="")
    ev_ap = ev_sub.add_parser("apply", help="Snapshot and apply a pending proposal")
    ev_ap.add_argument("id")
    ev_rj = ev_sub.add_parser("reject", help="Reject a pending proposal")
    ev_rj.add_argument("id")
    ev_rb = ev_sub.add_parser("rollback", help="Restore a pre-apply snapshot")
    ev_rb.add_argument("snapshot_id")
    p_ev.set_defaults(func=cmd_evolve)

    p_brief = sub.add_parser("brief", help="Günlük özet çıkar")
    p_brief.add_argument("--month", help="Bütçe ayı (YYYY-MM)")
    p_brief.set_defaults(func=cmd_brief)

    p_project = sub.add_parser("project", help="Proje görevleri ve son beş not")
    p_project.add_argument("name")
    p_project.set_defaults(func=cmd_project)

    p_task = sub.add_parser("task", help="Görev yönetimi")
    t_sub = p_task.add_subparsers(dest="task_action", required=True)
    t_add = t_sub.add_parser("add", help="Yeni görev ekle")
    t_add.add_argument("--project", default="", help="Proje adı")
    t_add.add_argument("title", help="Görev başlığı")
    t_add.add_argument("--due", default="", help="Son tarih (YYYY-MM-DD)")
    t_add.add_argument("--priority", choices=VALID_PRIORITIES, default="normal")
    t_list = t_sub.add_parser("list", help="Görevleri listele")
    t_list.add_argument("--all", action="store_true", help="Tamamlananları da göster")
    t_done = t_sub.add_parser("done", help="Görevi tamamla")
    t_done.add_argument("id", type=int)
    t_rm = t_sub.add_parser("remove", help="Görevi sil")
    t_rm.add_argument("id", type=int)
    p_task.set_defaults(func=cmd_task)

    p_note = sub.add_parser("note", help="Kişisel notlar")
    n_sub = p_note.add_subparsers(dest="note_action", required=True)
    n_add = n_sub.add_parser("add", help="Yeni not ekle")
    n_add.add_argument("--project", default="", help="Proje adı")
    n_add.add_argument("title", help="Not başlığı")
    n_add.add_argument("--body", default="", help="Not içeriği")
    n_add.add_argument("--tag", default="genel", help="Etiket")
    n_list = n_sub.add_parser("list", help="Notları listele")
    n_list.add_argument("--tag", default="", help="Etikete göre filtrele")
    n_search = n_sub.add_parser("search", help="Notlarda ara")
    n_search.add_argument("query", help="Arama metni")
    n_rm = n_sub.add_parser("remove", help="Not sil")
    n_rm.add_argument("id", type=int)
    p_note.set_defaults(func=cmd_note)

    p_budget = sub.add_parser("budget", help="Basit aylık harcama takibi")
    b_sub = p_budget.add_subparsers(dest="budget_action", required=True)
    b_status = b_sub.add_parser("status", help="Aylık bütçe durumu")
    b_status.add_argument("--month", help="Ay (YYYY-MM)")
    b_add = b_sub.add_parser("add", help="Harcama ekle")
    b_add.add_argument("--amount", type=float, required=True)
    b_add.add_argument("--category", required=True)
    b_add.add_argument("--note", default="")
    b_add.add_argument("--month", help="Ay (YYYY-MM)")
    b_add.add_argument("--currency", default="", help="Para birimi (boşsa aktif birim)")
    b_cap = b_sub.add_parser("cap", help="Aylık limit ayarla")
    b_cap.add_argument("--amount", type=float, required=True)
    b_cap.add_argument("--currency", default="", help="Para birimi (ör. TRY, USD, EUR)")
    p_budget.set_defaults(func=cmd_budget)

    p_weekly = sub.add_parser("weekly", help="Haftalık değerlendirme raporu çıkar")
    p_weekly.add_argument("--save", action="store_true", help="Raporu ~/.luma-life/reports/ altına kaydet")
    p_weekly.set_defaults(func=cmd_weekly)

    p_export = sub.add_parser("export", help="Görev, not ve harcamaları dışa aktar")
    p_export.add_argument("--format", choices=("md", "json"), default="md")
    p_export.add_argument("--output", default="", help="Kaydedilecek dosya yolu (boşsa ekrana yazar)")
    p_export.set_defaults(func=cmd_export)

    p_backup = sub.add_parser("backup", help="Create a full local ZIP backup (db, profile, custom upgrades)")
    p_backup.add_argument("--output", default="", help="Optional output ZIP file path")
    p_backup.set_defaults(func=cmd_backup)

    p_restore = sub.add_parser("restore", help="Restore a local backup from snapshot ID or ZIP path")
    p_restore.add_argument("target", help="Snapshot ID or path to a backup .zip file")
    p_restore.set_defaults(func=cmd_restore)

    p_app = sub.add_parser("app", help="Start the live interactive local web app (127.0.0.1)")
    p_app.add_argument("--port", type=int, default=0, help="Port number (default: auto)")
    p_app.add_argument("--no-open", action="store_true", help="Do not open browser automatically")
    p_app.set_defaults(func=cmd_app)

    p_mem = sub.add_parser("memory", help="Structured local FTS5 memory bank")
    m_sub = p_mem.add_subparsers(dest="mem_action", required=True)
    m_add = m_sub.add_parser("add", help="Store a memory record")
    m_add.add_argument("title")
    m_add.add_argument("content")
    m_add.add_argument("--kind", choices=luma_memory.VALID_KINDS, default="fact")
    m_add.add_argument("--project", default="")
    m_add.add_argument("--tags", default="")
    m_add.add_argument("--importance", type=int, default=3)
    m_add.add_argument("--source", default="cli")
    m_add.add_argument("--signature", default="")
    m_s = m_sub.add_parser("search", help="Search memories (Turkish-safe FTS5 + symbol fallback)")
    m_s.add_argument("query")
    m_s.add_argument("--project", default="")
    m_s.add_argument("--kind", default="")
    m_s.add_argument("--limit", type=int, default=15)
    m_l = m_sub.add_parser("list", help="List recent memories")
    m_l.add_argument("--project", default="")
    m_l.add_argument("--kind", default="")
    m_l.add_argument("--limit", type=int, default=15)
    m_a = m_sub.add_parser("archive", help="Archive a memory record")
    m_a.add_argument("id", type=int)
    p_mem.set_defaults(func=cmd_memory)

    p_bs = sub.add_parser("bootstrap", help="Single-call JSON session resume snapshot")
    p_bs.add_argument("--project", default="")
    p_bs.add_argument("--since-revision", type=int, default=None)
    p_bs.set_defaults(func=cmd_bootstrap)

    p_pulse = sub.add_parser("pulse", help="One-click session pulse & auto-handoff")
    pu_sub = p_pulse.add_subparsers(dest="pulse_action", required=True)
    pu_c = pu_sub.add_parser("close", help="Aggregate today's tasks, plans, memories & gate receipt into a Handoff + Vault note")
    pu_c.add_argument("--project", default="")
    pu_c.add_argument("--title", default="")
    pu_c.add_argument("--next", default="")
    pu_c.add_argument("--blockers", default="")
    pu_c.add_argument("--no-sync", action="store_true", help="Skip syncing plans to vault/plans/")
    pu_o = pu_sub.add_parser("open", help="Show morning brief / compact quota-saving eco_prompt")
    pu_o.add_argument("--project", default="")
    pu_o.add_argument("--json", action="store_true", help="Output structured JSON")
    pu_w = pu_sub.add_parser("weekly", help="Personalized weekly R&D dossier in vault/weekly/ + optional safe auto-upgrade")
    pu_w.add_argument("--project", default="")
    pu_w.add_argument("--auto-apply", action="store_true", help="Snapshot and auto-apply gate-verified custom upgrades")
    pu_w.add_argument("--json", action="store_true", help="Output structured JSON")
    p_pulse.set_defaults(func=cmd_pulse)

    p_mcp = sub.add_parser("mcp-config", help="Print MCP server config JSON for AI clients")
    p_mcp.set_defaults(func=cmd_mcp_config)

    p_ho = sub.add_parser("handoff", help="Structured session handoff notes (devir notu)")
    ho_sub = p_ho.add_subparsers(dest="ho_action", required=True)
    ho_c = ho_sub.add_parser("create", help="Save a handoff note to SQLite + Vault")
    ho_c.add_argument("title")
    ho_c.add_argument("--project", default="")
    ho_c.add_argument("--done", default="")
    ho_c.add_argument("--next", default="")
    ho_c.add_argument("--blockers", default="")
    ho_c.add_argument("--decisions", default="")
    ho_c.add_argument("--files", default="")
    ho_lat = ho_sub.add_parser("latest", help="Show latest handoff note")
    ho_lat.add_argument("--project", default="")
    ho_ls = ho_sub.add_parser("list", help="List handoff notes")
    ho_ls.add_argument("--project", default="")
    ho_ls.add_argument("--limit", type=int, default=15)
    p_ho.set_defaults(func=cmd_handoff)

    p_v = sub.add_parser("vault", help="Obsidian-compatible Markdown knowledge vault ([[WikiLinks]] & backlinks)")
    v_sub = p_v.add_subparsers(dest="vault_action", required=True)
    v_add = v_sub.add_parser("add", help="Create or update a Markdown note in the vault")
    v_add.add_argument("title")
    v_add.add_argument("body")
    v_add.add_argument("--folder", default="")
    v_add.add_argument("--tags", default="")
    v_add.add_argument("--project", default="")
    v_rd = v_sub.add_parser("read", help="Read note with outgoing links and backlinks")
    v_rd.add_argument("ref")
    v_ls = v_sub.add_parser("list", help="List vault notes")
    v_ls.add_argument("--query", default="")
    v_ls.add_argument("--tag", default="")
    v_bl = v_sub.add_parser("backlinks", help="Show backlinks pointing to a note")
    v_bl.add_argument("ref")
    v_sub.add_parser("graph", help="Output vault knowledge graph JSON")
    v_sub.add_parser("sync", help="Sync plans/PRDs into vault/plans/")
    p_v.set_defaults(func=cmd_vault)

    p_plan = sub.add_parser("plan", help="Adaptive personal PRDs, GDDs, roadmaps, and milestones")
    pl_sub = p_plan.add_subparsers(dest="plan_action", required=True)
    pl_c = pl_sub.add_parser("create", help="Create a profile-adapted plan")
    pl_c.add_argument("title")
    pl_c.add_argument("--project", default="")
    pl_c.add_argument("--kind", default="", help="Auto-picked from profile if omitted (prd, gdd, research_plan, story_brief, goal_plan, roadmap, or custom)")
    pl_c.add_argument("--summary", default="")
    pl_c.add_argument("--blank", action="store_true", help="Create without starter milestones")
    pl_l = pl_sub.add_parser("list", help="List plans")
    pl_l.add_argument("--project", default="")
    pl_l.add_argument("--status", default="")
    pl_sh = pl_sub.add_parser("show", help="Show a plan in Markdown")
    pl_sh.add_argument("id", type=int)
    pl_sec = pl_sub.add_parser("section", help="Add or update a custom section on a plan")
    pl_sec.add_argument("id", type=int)
    pl_sec.add_argument("--heading", required=True)
    pl_sec.add_argument("--content", required=True)
    pl_ma = pl_sub.add_parser("milestone-add", help="Add a milestone to a plan")
    pl_ma.add_argument("plan_id", type=int)
    pl_ma.add_argument("title")
    pl_ma.add_argument("--code", default="")
    pl_ma.add_argument("--deliverable", default="")
    pl_ma.add_argument("--due", default="")
    pl_ms = pl_sub.add_parser("milestone-status", help="Update milestone status")
    pl_ms.add_argument("milestone_id", type=int)
    pl_ms.add_argument("status", choices=luma_plans.VALID_MILESTONE_STATUSES)
    pl_mt = pl_sub.add_parser("milestone-to-task", help="Promote a milestone to a task")
    pl_mt.add_argument("milestone_id", type=int)
    pl_ex = pl_sub.add_parser("export", help="Export a plan as Markdown")
    pl_ex.add_argument("id", type=int)
    pl_ex.add_argument("--output", default="")
    p_plan.set_defaults(func=cmd_plan)

    p_dash = sub.add_parser("dashboard", help="Yerel HTML kişisel özet panosunu oluştur ve tarayıcıda aç")
    p_dash.add_argument("--month", help="Bütçe ayı (YYYY-MM)")
    p_dash.add_argument("--output", default="", help="Özel HTML çıktı yolu (varsayılan ~/.luma-life/dashboard.html)")
    p_dash.add_argument("--no-open", action="store_true", help="Tarayıcıda otomatik açma")
    p_dash.set_defaults(func=cmd_dashboard)

    p_doc = sub.add_parser("doctor", help="Yerel depolama sağlık kontrolü")
    p_doc.set_defaults(func=cmd_doctor)

    p_fr = sub.add_parser("friction", help="Closed-loop friction tracking across sessions")
    fr_sub = p_fr.add_subparsers(dest="friction_action", required=True)
    fr_a = fr_sub.add_parser("add", help="Log a friction event")
    fr_a.add_argument("--project", default="")
    fr_a.add_argument("--fingerprint", required=True)
    fr_a.add_argument("--session-id", required=True)
    fr_a.add_argument("--tool", default="luma")
    fr_a.add_argument("--summary", default="")
    fr_a.add_argument("--minutes", type=int, default=0)
    fr_a.add_argument("--json", action="store_true")
    fr_l = fr_sub.add_parser("list", help="List friction events or 2+ session candidates")
    fr_l.add_argument("--project", default="")
    fr_l.add_argument("--candidates", action="store_true")
    fr_l.add_argument("--json", action="store_true")
    fr_r = fr_sub.add_parser("resolve", help="Mark a friction candidate resolved")
    fr_r.add_argument("--project", default="")
    fr_r.add_argument("--fingerprint", required=True)
    fr_r.add_argument("--decision", required=True)
    fr_r.add_argument("--review-days", type=int, default=14)
    fr_r.add_argument("--json", action="store_true")
    fr_v = fr_sub.add_parser("verify", help="Verify resolved improvements past review date")
    fr_v.add_argument("--json", action="store_true")
    p_fr.set_defaults(func=cmd_friction)

    p_pk = sub.add_parser("pack", help="Shareable custom-skills/templates/rules packs (luma-gate verified)")
    pk_sub = p_pk.add_subparsers(dest="pack_action", required=True)
    pk_e = pk_sub.add_parser("export", help="Export verified .luma-pack.zip")
    pk_e.add_argument("name")
    pk_e.add_argument("--output", default="")
    pk_e.add_argument("--description", default="")
    pk_e.add_argument("--json", action="store_true")
    pk_i = pk_sub.add_parser("import", help="Verify and optionally install .luma-pack.zip")
    pk_i.add_argument("zip_path")
    pk_i.add_argument("--apply", action="store_true")
    pk_i.add_argument("--json", action="store_true")
    p_pk.set_defaults(func=cmd_pack)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "origin", False):
        print(ORIGIN_TEXT)
        return 0
    if not getattr(args, "command", None):
        parser.print_help()
        return 2
    try:
        return int(args.func(args))
    except ValueError as exc:
        print(f"[ERR] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
