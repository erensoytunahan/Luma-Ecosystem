#!/usr/bin/env python3
"""Luma Dashboard — Static local HTML summary generator extracted from luma_life.py."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import sys
import webbrowser
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))


def cmd_dashboard(args: argparse.Namespace) -> int:
    import luma_evolve
    import luma_life
    import luma_profile
    label = luma_life.label
    month = luma_life.validate_month(args.month) if args.month else luma_life.current_month()
    profile = luma_profile.load_profile()
    use_en = luma_profile.profile_exists() and str(profile.get("language", "tr")).lower() == "en"
    tools = profile.get("ai_tools") or []
    inbox_pending = luma_evolve.list_inbox(status="pending")
    prompts = luma_profile.starter_prompts(profile)

    conn = luma_life.get_conn()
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
    currency = luma_life.get_setting(conn, "currency", luma_life.DEFAULT_CURRENCY)
    cap = float(luma_life.get_setting(conn, "monthly_cap", str(luma_life.DEFAULT_MONTHLY_CAP)))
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

  {luma_life.core_panel()}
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

    out_path = Path(args.output).expanduser() if args.output else (luma_life.state_dir() / "dashboard.html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8")
    print(f"{t_copy['ok_msg']} {out_path}")
    if not args.no_open:
        webbrowser.open(out_path.resolve().as_uri())
    return 0
