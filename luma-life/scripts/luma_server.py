#!/usr/bin/env python3
"""Luma App — Hardened live local-first interactive web app (127.0.0.1, stdlib only)."""

from __future__ import annotations

import datetime as dt
import json
import secrets
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

_SCRIPT_DIR = Path(__file__).resolve().parent
_BUILD_SCRIPTS = _SCRIPT_DIR.parent.parent / "luma-build" / "scripts"
for _p in (str(_SCRIPT_DIR), str(_BUILD_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import luma_evolve  # noqa: E402
import luma_gate  # noqa: E402
import luma_life  # noqa: E402
import luma_memory  # noqa: E402
import luma_plans  # noqa: E402
import luma_profile  # noqa: E402
import luma_vault  # noqa: E402

CSP_HEADER = (
    "default-src 'none'; "
    "style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'; "
    "connect-src 'self';"
)


def collect_state(project: str = "") -> dict[str, Any]:
    proj = project.strip()
    month = luma_life.current_month()
    profile = luma_profile.load_profile()
    conn = luma_memory.get_conn()
    try:
        if proj:
            tasks = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT id, title, due_date, priority, done, project, created_at
                    FROM tasks
                    WHERE project = ?
                    ORDER BY done ASC,
                             CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                             CASE WHEN due_date = '' THEN 1 ELSE 0 END,
                             due_date ASC, id DESC
                    """,
                    (proj,),
                ).fetchall()
            ]
            notes = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, title, body, tag, project, created_at FROM notes WHERE project = ? ORDER BY id DESC LIMIT 30",
                    (proj,),
                ).fetchall()
            ]
        else:
            tasks = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT id, title, due_date, priority, done, project, created_at
                    FROM tasks
                    ORDER BY done ASC,
                             CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                             CASE WHEN due_date = '' THEN 1 ELSE 0 END,
                             due_date ASC, id DESC
                    """
                ).fetchall()
            ]
            notes = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, title, body, tag, project, created_at FROM notes ORDER BY id DESC LIMIT 30"
                ).fetchall()
            ]
        currency = luma_life.get_setting(conn, "currency", luma_life.DEFAULT_CURRENCY)
        cap = float(luma_life.get_setting(conn, "monthly_cap", str(luma_life.DEFAULT_MONTHLY_CAP)))
        expenses = [
            dict(r)
            for r in conn.execute(
                "SELECT id, month, amount, currency, category, note, created_at FROM expenses WHERE month = ? ORDER BY id DESC LIMIT 25",
                (month,),
            ).fetchall()
        ]
        cat_rows = conn.execute(
            "SELECT category, currency, SUM(amount) AS subtotal FROM expenses WHERE month = ? GROUP BY category, currency ORDER BY subtotal DESC",
            (month,),
        ).fetchall()
    finally:
        conn.close()

    spent = sum(float(r["subtotal"]) for r in cat_rows if r["currency"] == currency)
    today = dt.date.today().isoformat()
    overdue = sum(1 for t in tasks if not t["done"] and t["due_date"] and t["due_date"] < today)
    mem_res = luma_memory.search_memories("", project=proj, limit=15)
    return {
        "today": today,
        "month": month,
        "project": proj,
        "projects": luma_memory.list_projects(),
        "search_mode": "fts5_bm25" if luma_memory.supports_fts5() else "fallback_like",
        "profile": profile,
        "profile_exists": luma_profile.profile_exists(),
        "ai_tools": profile.get("ai_tools") or [],
        "starter_prompts": luma_profile.starter_prompts(profile),
        "tasks": tasks,
        "overdue_count": overdue,
        "notes": notes,
        "memories": mem_res["results"],
        "plans": luma_plans.list_plans(project=proj, limit=10),
        "handoffs": luma_vault.list_handoffs(project=proj, limit=5),
        "vault_notes": luma_vault.list_vault_notes()[:15],
        "vault_graph": luma_vault.build_graph(),
        "vault_path": str(luma_vault.vault_dir()),
        "insights": luma_memory.compute_weekly_insights(proj),
        "latest_gate": luma_memory.latest_gate_receipt(proj),
        "expenses": expenses,
        "budget": {
            "currency": currency,
            "cap": cap,
            "spent": round(spent, 2),
            "remaining": round(cap - spent, 2) if cap > 0 else None,
            "categories": [dict(r) for r in cat_rows],
        },
        "inbox": luma_evolve.list_inbox(),
    }


def render_app_html(csrf_token: str) -> str:
    token_js = json.dumps(csrf_token)
    return f"""<!DOCTYPE html>
<!-- way_of_avci · made by avci (avcomr) alongside Orbit · gift for all beloved users -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP_HEADER}">
<title>Luma — Personal AI OS</title>
<style>
  :root {{
    --bg:#0b1220; --surface:#131d31; --card:#17233a; --text:#f1f5f9; --muted:#94a3b8;
    --border:#263653; --accent:#38bdf8; --ok:#34d399; --warn:#fbbf24; --danger:#fb7185;
  }}
  body.light {{
    --bg:#f1f5f9; --surface:#ffffff; --card:#ffffff; --text:#0f172a; --muted:#475569;
    --border:#cbd5e1; --accent:#0284c7; --ok:#059669; --warn:#d97706; --danger:#e11d48;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.45; }}
  .wrap {{ max-width:1180px; margin:0 auto; padding:24px 18px 64px; }}
  header {{ display:flex; justify-content:space-between; align-items:center; gap:12px; margin-bottom:16px; flex-wrap:wrap; }}
  h1 {{ margin:0; font-size:1.55rem; letter-spacing:-0.02em; }}
  .sub {{ color:var(--muted); font-size:0.86rem; }}
  .toolbar {{ display:flex; gap:8px; flex-wrap:wrap; align-items:center; margin-bottom:18px; }}
  .btn {{ background:var(--accent); color:#04101d; border:none; border-radius:9px; padding:8px 13px; font-weight:700; cursor:pointer; font-size:0.84rem; }}
  .btn.ghost {{ background:var(--surface); color:var(--text); border:1px solid var(--border); font-weight:600; }}
  .btn.ok {{ background:var(--ok); color:#052e16; }}
  .btn.danger {{ background:var(--danger); color:#fff; }}
  .btn.sm {{ padding:4px 9px; font-size:0.78rem; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(175px,1fr)); gap:12px; margin-bottom:18px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:14px; }}
  .kpi .lbl {{ color:var(--muted); font-size:0.8rem; }}
  .kpi .val {{ font-size:1.45rem; font-weight:800; margin-top:4px; }}
  .grid {{ display:grid; grid-template-columns:1.18fr 0.82fr; gap:16px; }}
  @media(max-width:900px) {{ .grid {{ grid-template-columns:1fr; }} }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:17px; margin-bottom:16px; }}
  .card h2 {{ margin:0 0 11px; font-size:1.03rem; display:flex; justify-content:space-between; align-items:center; gap:8px; }}
  form.row {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:11px; }}
  input, select, textarea {{
    font:inherit; background:var(--surface); color:var(--text); border:1px solid var(--border);
    border-radius:8px; padding:7px 10px; font-size:0.86rem;
  }}
  textarea {{ width:100%; min-height:110px; resize:vertical; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }}
  input.grow {{ flex:1; min-width:140px; }}
  ul.list {{ list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:8px; }}
  li.item {{ display:flex; align-items:center; gap:8px; padding:9px 11px; border:1px solid var(--border); border-radius:10px; flex-wrap:wrap; }}
  li.item.done .title {{ text-decoration:line-through; color:var(--muted); }}
  .title {{ flex:1; min-width:140px; overflow-wrap:anywhere; }}
  .badge {{ font-size:0.69rem; text-transform:uppercase; font-weight:700; padding:2px 8px; border-radius:999px; }}
  .b-high {{ background:rgba(251,113,133,0.18); color:var(--danger); }}
  .b-normal {{ background:rgba(56,189,248,0.18); color:var(--accent); }}
  .b-low {{ background:rgba(148,163,184,0.2); color:var(--muted); }}
  .b-ok {{ background:rgba(52,211,153,0.18); color:var(--ok); }}
  .pill {{ display:inline-block; font-size:0.74rem; padding:3px 9px; border-radius:999px; border:1px solid var(--border); margin:2px 5px 2px 0; color:var(--accent); }}
  .prompt {{ padding:9px 11px; border:1px dashed var(--border); border-radius:9px; font-size:0.85rem; cursor:pointer; }}
  .prompt:hover {{ border-color:var(--accent); }}
  .empty {{ color:var(--muted); font-style:italic; font-size:0.86rem; }}
  .toast {{
    position:fixed; right:18px; bottom:18px; max-width:360px; padding:12px 14px;
    background:var(--card); color:var(--text); border:1px solid var(--accent);
    border-radius:10px; font-size:0.84rem; opacity:0; pointer-events:none; transition:opacity 0.2s; z-index:99;
  }}
  .toast.show {{ opacity:1; }}
  .bar-bg {{ width:100%; height:8px; background:var(--border); border-radius:999px; overflow:hidden; margin:8px 0 11px; }}
  .bar-fill {{ height:100%; background:var(--accent); }}
  .bar-fill.over {{ background:var(--danger); }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1 id="hdr-title">Luma OS</h1>
      <div class="sub" id="hdr-sub">Local Workspace</div>
    </div>
    <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
      <button class="btn" id="btn-pulse-open">Morning Brief</button>
      <button class="btn ok" id="btn-pulse">Close Session</button>
      <button class="btn ghost" id="btn-analyze">Analyze &amp; Evolve</button>
      <button class="btn ghost" id="btn-theme">Theme</button>
    </div>
  </header>

  <div class="toolbar">
    <select id="active-project"><option value="">All projects</option></select>
    <input class="grow" id="global-search" placeholder="Search memories, tasks, notes (Turkish &amp; symbols OK)...">
    <button class="btn ghost" id="btn-search">Search</button>
    <span class="sub" id="search-mode-pill"></span>
  </div>

  <section class="card" id="onboarding-card" hidden>
    <h2 id="h-onboarding">Welcome to Luma — Quick 1-Step Setup</h2>
    <div class="sub" id="ob-sub" style="margin-bottom:10px">Tell Luma a bit about you once. It stays 100% local and shapes your plans, prompts, and vault.</div>
    <form class="row" id="f-onboarding">
      <input class="grow" id="ob-name" placeholder="Your name (optional)">
      <select id="ob-lang"><option value="tr">Türkçe (TR)</option><option value="en">English (EN)</option></select>
      <select id="ob-domain">
        <option value="general">general</option>
        <option value="software">software</option>
        <option value="game-dev">game-dev</option>
        <option value="biochemistry">biochemistry</option>
        <option value="journalism">journalism</option>
        <option value="student">student</option>
      </select>
      <select id="ob-level"><option value="beginner">beginner</option><option value="learner">learner</option><option value="pro">pro</option></select>
      <select id="ob-budget"><option value="eco">eco (quota-saver)</option><option value="balanced">balanced</option></select>
      <button class="btn ok" type="submit" id="ob-submit">Setup My Workspace</button>
    </form>
  </section>

  <section class="card" id="pulse-card" hidden>
    <h2><span id="h-pulse">Morning Brief (Eco-Prompt)</span>
      <span style="display:flex;gap:6px">
        <button class="btn ok sm" id="btn-copy-pulse" type="button">Copy Eco-Prompt</button>
        <button class="btn ghost sm" id="btn-close-pulse" type="button">Close</button>
      </span>
    </h2>
    <pre id="pulse-prompt" style="margin:0;white-space:pre-wrap;font-size:0.84rem;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:11px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace"></pre>
  </section>

  <section class="card" id="search-card" hidden>
    <h2 id="h-search">Search Results <button class="btn ghost sm" id="btn-clear-search">Clear</button></h2>
    <ul class="list" id="search-results"></ul>
  </section>

  <section class="kpis" id="kpis"></section>

  <div class="grid">
    <div>
      <section class="card">
        <h2 id="h-tasks">Tasks</h2>
        <form class="row" id="f-task">
          <input class="grow" id="task-title" placeholder="New task..." required>
          <input id="task-project" placeholder="project" style="width:105px">
          <input type="date" id="task-due">
          <select id="task-prio"><option value="normal">normal</option><option value="high">high</option><option value="low">low</option></select>
          <button class="btn" type="submit">Add</button>
        </form>
        <ul class="list" id="tasks-list"></ul>
      </section>

      <section class="card">
        <h2 id="h-memory">Memory Bank (FTS5)</h2>
        <form class="row" id="f-memory">
          <input class="grow" id="mem-title" placeholder="Memory title..." required>
          <select id="mem-kind">
            <option value="fact">fact</option>
            <option value="decision">decision</option>
            <option value="preference">preference</option>
            <option value="lesson">lesson</option>
            <option value="anti_loop">anti_loop</option>
          </select>
          <input class="grow" id="mem-content" placeholder="Content / lesson / decision..." required>
          <button class="btn" type="submit">Store</button>
        </form>
        <ul class="list" id="mem-list"></ul>
      </section>

      <section class="card">
        <h2 id="h-plans">Plans, PRDs &amp; Milestones</h2>
        <form class="row" id="f-plan">
          <input class="grow" id="plan-title" placeholder="Plan / PRD title..." required>
          <select id="plan-kind">
            <option value="">auto (from profile)</option>
            <option value="prd">prd</option>
            <option value="gdd">gdd</option>
            <option value="research_plan">research_plan</option>
            <option value="story_brief">story_brief</option>
            <option value="goal_plan">goal_plan</option>
            <option value="roadmap">roadmap</option>
            <option value="checklist">checklist</option>
          </select>
          <input id="plan-custom-kind" placeholder="or custom kind" style="width:120px">
          <button class="btn" type="submit">Create</button>
        </form>
        <ul class="list" id="plans-list"></ul>
      </section>

      <section class="card">
        <h2 id="h-handoffs">Session Handoff (Devir Notu)</h2>
        <form class="row" id="f-handoff">
          <input class="grow" id="ho-title" placeholder="Handoff title..." required>
          <input class="grow" id="ho-done" placeholder="Done summary...">
          <input class="grow" id="ho-next" placeholder="Next steps...">
          <input class="grow" id="ho-blockers" placeholder="Blockers (optional)">
          <button class="btn" type="submit">Save Handoff</button>
        </form>
        <ul class="list" id="handoff-list"></ul>
      </section>

      <section class="card">
        <h2 id="h-vault">Knowledge Vault (Obsidian [[WikiLinks]]) <button class="btn ghost sm" id="btn-vault-sync" type="button">Sync Plans</button></h2>
        <form class="row" id="f-vault">
          <input class="grow" id="vt-title" placeholder="Note title..." required>
          <input id="vt-tags" placeholder="tags,comma" style="width:110px">
          <input class="grow" id="vt-body" placeholder="Use [[WikiLinks]] and #tags..." required>
          <button class="btn ghost sm" id="btn-suggest-links" type="button">Suggest [[Links]]</button>
          <button class="btn" type="submit">Save Note</button>
        </form>
        <div id="vault-suggest-row" style="margin-bottom:8px;display:flex;gap:6px;flex-wrap:wrap;align-items:center" hidden></div>
        <div id="vault-graph-wrap" style="margin-bottom:10px"></div>
        <div id="vault-reader" style="margin:10px 0;padding:12px;border:1px solid var(--border);border-radius:10px;background:var(--surface)" hidden></div>
        <ul class="list" id="vault-list"></ul>
      </section>

      <section class="card">
        <h2 id="h-notes">Notes</h2>
        <form class="row" id="f-note">
          <input class="grow" id="note-title" placeholder="Title..." required>
          <input id="note-tag" placeholder="tag" style="width:90px">
          <input class="grow" id="note-body" placeholder="Short note...">
          <button class="btn" type="submit">Save</button>
        </form>
        <ul class="list" id="notes-list"></ul>
      </section>
    </div>

    <div>
      <section class="card">
        <h2 id="h-profile">Profile &amp; AI Tools</h2>
        <form class="row" id="f-profile">
          <input class="grow" id="pf-name" placeholder="Name">
          <select id="pf-lang"><option value="tr">TR</option><option value="en">EN</option></select>
          <select id="pf-level"><option value="beginner">beginner</option><option value="learner">learner</option><option value="pro">pro</option></select>
          <select id="pf-domain">
            <option value="general">general</option>
            <option value="software">software</option>
            <option value="game-dev">game-dev</option>
            <option value="biochemistry">biochemistry</option>
            <option value="journalism">journalism</option>
            <option value="student">student</option>
          </select>
          <select id="pf-tone"><option value="plain">plain</option><option value="concise">concise</option><option value="detailed">detailed</option></select>
          <select id="pf-budget"><option value="balanced">balanced</option><option value="eco">eco (quota-saver)</option></select>
          <input id="pf-currency" style="width:70px" placeholder="TRY">
          <button class="btn" type="submit">Save</button>
        </form>
        <div id="ai-tools"></div>
      </section>

      <section class="card">
        <h2 id="h-gate">Luma Gate (Static Scan)</h2>
        <form class="row" id="f-gate">
          <input class="grow" id="gate-path" placeholder="/path/to/project" required>
          <button class="btn" type="submit">Scan</button>
        </form>
        <div id="gate-out" class="sub">100% static check — never executes project code.</div>
      </section>

      <section class="card">
        <h2 id="h-inbox">Upgrade Inbox</h2>
        <ul class="list" id="inbox-list"></ul>
      </section>

      <section class="card">
        <h2 id="h-budget">Budget</h2>
        <div id="budget-meta" class="sub"></div>
        <div class="bar-bg"><div class="bar-fill" id="budget-bar"></div></div>
        <form class="row" id="f-expense">
          <input type="number" step="0.01" id="exp-amt" placeholder="Amount" style="width:96px" required>
          <input class="grow" id="exp-cat" placeholder="Category" required>
          <button class="btn" type="submit">Add</button>
        </form>
        <ul class="list" id="exp-list"></ul>
      </section>

      <section class="card">
        <h2 id="h-prompts">Quick Prompts</h2>
        <ul class="list" id="prompts-list"></ul>
      </section>
    </div>
  </div>
</div>

<div id="toast" class="toast" role="status" aria-live="polite"></div>
<script>
const TOKEN = {token_js};
let STATE = null;
let ACTIVE_PROJECT = '';

function mk(tag, attrs = {{}}, ...children) {{
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {{}})) {{
    if (v === null || v === undefined || v === false) continue;
    if (k === 'className') node.className = v;
    else if (k === 'dataset') {{
      for (const [dk, dv] of Object.entries(v)) node.dataset[dk] = String(dv);
    }} else if (k === 'selected') node.selected = Boolean(v);
    else node.setAttribute(k, String(v));
  }}
  for (const ch of children) {{
    if (ch === null || ch === undefined || ch === false) continue;
    node.appendChild(typeof ch === 'string' || typeof ch === 'number' ? document.createTextNode(String(ch)) : ch);
  }}
  return node;
}}
function showToast(msg, ms = 2600) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(window._lumaToast);
  window._lumaToast = setTimeout(() => el.classList.remove('show'), ms);
}}
async function api(path, body = null) {{
  const headers = {{ 'X-Luma-Token': TOKEN }};
  const opts = body === null
    ? {{ method: 'GET', headers }}
    : {{
        method: 'POST',
        headers: {{ ...headers, 'Content-Type': 'application/json' }},
        body: JSON.stringify(body),
      }};
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
  return data;
}}
function copyText(text) {{
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    navigator.clipboard.writeText(text).then(() => showToast('Copied!')).catch(() => showToast('Copied!'));
  }} else {{ showToast('Copied!'); }}
}}
function render() {{
  if (!STATE) return;
  const en = STATE.profile.language === 'en';
  document.documentElement.lang = en ? 'en' : 'tr';
  document.getElementById('hdr-title').textContent = en ? 'Luma OS — Local Workspace' : 'Luma OS — Yerel Çalışma Alanı';
  document.getElementById('hdr-sub').textContent = `${{STATE.today}} • ${{STATE.month}} • 127.0.0.1 • ${{STATE.search_mode}}`;
  document.getElementById('search-mode-pill').textContent = `engine: ${{STATE.search_mode}}`;
  document.getElementById('btn-pulse-open').textContent = en ? 'Morning Brief' : 'Sabah Özeti';
  document.getElementById('btn-pulse').textContent = en ? 'Close Session' : 'Oturumu Kapat';
  document.getElementById('btn-analyze').textContent = en ? 'Analyze & Evolve' : 'Analiz Et & Geliştir';
  document.getElementById('onboarding-card').hidden = Boolean(STATE.profile_exists);
  document.getElementById('h-onboarding').textContent = en ? 'Welcome to Luma — Quick 1-Step Setup' : 'Luma\'ya Hoş Geldin — Tek Adımda Kurulum';
  document.getElementById('ob-submit').textContent = en ? 'Setup My Workspace' : 'Çalışma Alanımı Kur';
  document.getElementById('h-pulse').textContent = en ? 'Morning Brief (Eco-Prompt)' : 'Sabah Özeti (Kota Dostu Prompt)';
  document.getElementById('btn-copy-pulse').textContent = en ? 'Copy Eco-Prompt' : 'Promptu Kopyala';
  document.getElementById('btn-close-pulse').textContent = en ? 'Close' : 'Kapat';
  document.getElementById('h-tasks').textContent = en ? 'Tasks' : 'Görevler';
  document.getElementById('h-memory').textContent = en ? 'Memory Bank (FTS5)' : 'Hafıza Bankası (FTS5)';
  document.getElementById('h-notes').textContent = en ? 'Notes' : 'Notlar';
  document.getElementById('h-profile').textContent = en ? 'Profile & AI Tools' : 'Profil & AI Araçları';
  document.getElementById('h-inbox').textContent = (en ? 'Upgrade Inbox' : 'Geliştirme Kutusu') + ` (${{STATE.inbox.filter(x => x.status === 'pending').length}})`;
  document.getElementById('h-budget').textContent = (en ? 'Budget' : 'Bütçe') + ` (${{STATE.month}})`;

  const sel = document.getElementById('active-project');
  sel.replaceChildren(
    mk('option', {{ value: '' }}, en ? 'All projects' : 'Tüm projeler'),
    ...(STATE.projects || []).map(p => mk('option', {{ value: p, selected: p === ACTIVE_PROJECT }}, p))
  );

  const openCnt = STATE.tasks.filter(t => !t.done).length;
  const ins = STATE.insights || {{}};
  const rem = STATE.budget.remaining === null ? (en ? 'Unlimited' : 'Limitsiz') : `${{STATE.budget.remaining.toFixed(2)}} ${{STATE.budget.currency}}`;
  const kpi = (lbl, val) => mk('div', {{ className: 'kpi' }}, mk('div', {{ className: 'lbl' }}, lbl), mk('div', {{ className: 'val' }}, val));
  document.getElementById('kpis').replaceChildren(
    kpi(en ? 'Open Tasks' : 'Açık Görev', openCnt),
    kpi(en ? 'Done (7d)' : 'Biten (7g)', ins.completed_7d ?? 0),
    kpi(en ? 'Overdue / Stale' : 'Geciken / Bekleyen', `${{ins.overdue_count ?? 0}} / ${{ins.stale_tasks_14d ?? 0}}`),
    kpi(en ? 'Memories' : 'Hafıza', STATE.memories.length),
    kpi(en ? 'Budget Left' : 'Kalan Bütçe', rem),
  );

  const tasksList = document.getElementById('tasks-list');
  tasksList.replaceChildren(...(STATE.tasks.length ? STATE.tasks.map(t =>
    mk('li', {{ className: 'item' + (t.done ? ' done' : '') }},
      mk('span', {{ className: 'badge b-' + t.priority }}, t.priority),
      mk('span', {{ className: 'title' }},
        t.project ? mk('span', {{ className: 'pill' }}, t.project) : null,
        t.title + ' ',
        t.due_date ? mk('span', {{ className: 'sub' }}, `(${{t.due_date}})`) : null,
      ),
      !t.done ? mk('button', {{ className: 'btn ok sm', dataset: {{ done: t.id }} }}, '✓') : null,
      mk('button', {{ className: 'btn ghost sm', dataset: {{ rmTask: t.id }} }}, '✕'),
    )
  ) : [mk('li', {{ className: 'empty' }}, en ? 'No tasks.' : 'Görev yok.')]));

  const memList = document.getElementById('mem-list');
  memList.replaceChildren(...(STATE.memories.length ? STATE.memories.map(m =>
    mk('li', {{ className: 'item' }},
      mk('span', {{ className: 'badge b-' + (m.kind === 'anti_loop' ? 'high' : (m.kind === 'decision' ? 'ok' : 'normal')) }}, m.kind),
      mk('span', {{ className: 'title' }}, mk('strong', {{}}, m.title), mk('div', {{ className: 'sub' }}, m.content)),
      mk('button', {{ className: 'btn ghost sm', dataset: {{ archMem: m.id }} }}, '✕'),
    )
  ) : [mk('li', {{ className: 'empty' }}, en ? 'No memories yet.' : 'Henüz hafıza kaydı yok.')]));

  const plansList = document.getElementById('plans-list');
  const nextStatus = (st) => st === 'pending' ? 'in_progress' : (st === 'in_progress' ? 'done' : 'pending');
  plansList.replaceChildren(...((STATE.plans || []).length ? STATE.plans.map(pl =>
    mk('li', {{ className: 'item', style: 'flex-direction:column;align-items:stretch' }},
      mk('div', {{ style: 'display:flex;gap:8px;align-items:center;flex-wrap:wrap' }},
        mk('span', {{ className: 'badge b-normal' }}, pl.kind),
        mk('strong', {{ className: 'title' }}, pl.title),
        mk('span', {{ className: 'sub' }}, `${{pl.progress.done}}/${{pl.progress.total}}`),
      ),
      ...(pl.milestones || []).map(m =>
        mk('div', {{ style: 'display:flex;gap:6px;align-items:center;padding-left:8px;flex-wrap:wrap' }},
          mk('span', {{ className: 'badge b-' + (m.status === 'done' ? 'ok' : (m.status === 'in_progress' ? 'normal' : 'low')) }}, m.status),
          mk('span', {{ className: 'title sub' }}, `${{m.code}} ${{m.title}}`),
          mk('button', {{ className: 'btn ghost sm', dataset: {{ msId: m.id, msNext: nextStatus(m.status) }} }}, '→ ' + nextStatus(m.status)),
          mk('button', {{ className: 'btn ok sm', dataset: {{ msTask: m.id }} }}, '→ Task'),
        )
      ),
    )
  ) : [mk('li', {{ className: 'empty' }}, en ? 'No plans yet. Create one adapted to your profile.' : 'Henüz plan yok. Profiline uyarlanmış bir plan oluştur.')]));

  const hoList = document.getElementById('handoff-list');
  hoList.replaceChildren(...((STATE.handoffs || []).length ? STATE.handoffs.map(h =>
    mk('li', {{ className: 'item' }},
      mk('span', {{ className: 'badge b-normal' }}, h.project || 'general'),
      mk('span', {{ className: 'title' }},
        mk('strong', {{}}, h.title),
        h.done_summary ? mk('div', {{ className: 'sub' }}, `Done: ${{h.done_summary}}`) : null,
        h.next_steps ? mk('div', {{ className: 'sub' }}, `Next: ${{h.next_steps}}`) : null,
      ),
    )
  ) : [mk('li', {{ className: 'empty' }}, en ? 'No handoff notes yet.' : 'Henüz devir notu yok.')]));

  const gWrap = document.getElementById('vault-graph-wrap');
  const graph = STATE.vault_graph || {{ nodes: [], edges: [] }};
  if ((graph.nodes || []).length) {{
    const ns = 'http://www.w3.org/2000/svg';
    const W = 460, H = 170, cx = W / 2, cy = H / 2, r = Math.min(cx, cy) - 34;
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', `0 0 ${{W}} ${{H}}`);
    svg.setAttribute('width', '100%');
    svg.setAttribute('height', String(H));
    svg.setAttribute('style', 'border:1px solid var(--border);border-radius:10px;background:var(--surface)');
    const pos = {{}};
    const shown = graph.nodes.slice(0, 14);
    shown.forEach((n, idx) => {{
      const ang = (Math.PI * 2 * idx) / shown.length - Math.PI / 2;
      pos[n.id] = {{ x: cx + r * Math.cos(ang), y: cy + r * Math.sin(ang) }};
    }});
    (graph.edges || []).forEach(e => {{
      if (!pos[e.source] || !pos[e.target]) return;
      const line = document.createElementNS(ns, 'line');
      line.setAttribute('x1', String(pos[e.source].x));
      line.setAttribute('y1', String(pos[e.source].y));
      line.setAttribute('x2', String(pos[e.target].x));
      line.setAttribute('y2', String(pos[e.target].y));
      line.setAttribute('stroke', '#38bdf8');
      line.setAttribute('stroke-opacity', '0.45');
      line.setAttribute('stroke-width', '1.4');
      svg.appendChild(line);
    }});
    shown.forEach(n => {{
      const p = pos[n.id];
      const dot = document.createElementNS(ns, 'circle');
      dot.setAttribute('cx', String(p.x));
      dot.setAttribute('cy', String(p.y));
      dot.setAttribute('r', n.exists ? '6' : '4');
      dot.setAttribute('fill', n.exists ? '#34d399' : '#94a3b8');
      dot.setAttribute('data-open-note', String(n.id));
      dot.setAttribute('data-note-title', String(n.title || n.id));
      dot.setAttribute('style', 'cursor:pointer');
      svg.appendChild(dot);
      const lbl = document.createElementNS(ns, 'text');
      lbl.setAttribute('x', String(p.x));
      lbl.setAttribute('y', String(p.y - 9));
      lbl.setAttribute('text-anchor', 'middle');
      lbl.setAttribute('fill', '#94a3b8');
      lbl.setAttribute('font-size', '9');
      lbl.setAttribute('data-open-note', String(n.id));
      lbl.setAttribute('data-note-title', String(n.title || n.id));
      lbl.setAttribute('style', 'cursor:pointer');
      lbl.textContent = String(n.title || n.id).slice(0, 14);
      svg.appendChild(lbl);
    }});
    gWrap.replaceChildren(svg);
  }} else {{
    gWrap.replaceChildren();
  }}

  const vList = document.getElementById('vault-list');
  vList.replaceChildren(...((STATE.vault_notes || []).length ? STATE.vault_notes.map(vn =>
    mk('li', {{ className: 'item' }},
      mk('span', {{ className: 'badge b-ok' }}, vn.folder || 'root'),
      mk('span', {{ className: 'title' }},
        mk('strong', {{}}, vn.title),
        mk('div', {{ className: 'sub' }}, `${{vn.rel_path}} • links:${{(vn.links || []).length}} • backlinks:${{vn.backlink_count || 0}}`),
      ),
      mk('button', {{ className: 'btn ghost sm', dataset: {{ openNote: vn.rel_path, noteTitle: vn.title }} }}, en ? 'Open' : 'Aç'),
    )
  ) : [mk('li', {{ className: 'empty' }}, en ? 'Vault is empty. Add a note with [[WikiLinks]].' : 'Vault boş. [[WikiLinks]] ile not ekle.')]));

  const notesList = document.getElementById('notes-list');
  notesList.replaceChildren(...(STATE.notes.length ? STATE.notes.map(n =>
    mk('li', {{ className: 'item' }},
      mk('span', {{ className: 'badge b-ok' }}, n.tag),
      mk('span', {{ className: 'title' }}, mk('strong', {{}}, n.title), n.body ? mk('div', {{ className: 'sub' }}, n.body) : null),
      mk('button', {{ className: 'btn ghost sm', dataset: {{ rmNote: n.id }} }}, '✕'),
    )
  ) : [mk('li', {{ className: 'empty' }}, en ? 'No notes.' : 'Not yok.')]));

  document.getElementById('prompts-list').replaceChildren(...STATE.starter_prompts.map(p =>
    mk('li', {{ className: 'prompt', dataset: {{ copy: p }} }}, p)
  ));

  document.getElementById('pf-name').value = STATE.profile.name || '';
  document.getElementById('pf-lang').value = STATE.profile.language || 'tr';
  document.getElementById('pf-level').value = STATE.profile.skill_level || 'beginner';
  document.getElementById('pf-domain').value = ['general','software','game-dev','biochemistry','journalism','student'].includes(STATE.profile.domain) ? STATE.profile.domain : 'general';
  document.getElementById('pf-tone').value = STATE.profile.tone || 'plain';
  document.getElementById('pf-budget').value = STATE.profile.budget_mode || 'balanced';
  document.getElementById('pf-currency').value = STATE.profile.currency || 'TRY';
  document.getElementById('ai-tools').replaceChildren(...(STATE.ai_tools.length
    ? STATE.ai_tools.map(t => mk('span', {{ className: 'pill' }}, t))
    : [mk('span', {{ className: 'empty' }}, en ? 'No AI tools detected.' : 'Algılanan AI aracı yok.')]));

  const inboxList = document.getElementById('inbox-list');
  inboxList.replaceChildren(...(STATE.inbox.length ? STATE.inbox.slice(0, 6).map(item =>
    mk('li', {{ className: 'item' }},
      mk('span', {{ className: 'badge b-' + (item.status === 'applied' ? 'ok' : (item.status === 'rejected' ? 'low' : 'normal')) }}, item.status),
      mk('span', {{ className: 'title' }}, mk('strong', {{}}, item.title), mk('div', {{ className: 'sub' }}, item.summary)),
      item.status === 'pending' ? mk('button', {{ className: 'btn ok sm', dataset: {{ apply: item.id }} }}, en ? 'Apply' : 'Uygula') : null,
      item.status === 'pending' ? mk('button', {{ className: 'btn ghost sm', dataset: {{ reject: item.id }} }}, '✕') : null,
      (item.status === 'applied' && item.snapshot_id) ? mk('button', {{ className: 'btn danger sm', dataset: {{ rollback: item.snapshot_id }} }}, en ? 'Rollback' : 'Geri Al') : null,
    )
  ) : [mk('li', {{ className: 'empty' }}, en ? 'Click Analyze & Evolve.' : 'Analiz Et & Geliştir butonuna tıkla.')]));

  const pct = STATE.budget.cap > 0 ? Math.min(100, (STATE.budget.spent / STATE.budget.cap) * 100) : 0;
  document.getElementById('budget-meta').textContent = `${{en ? 'Spent' : 'Harcanan'}}: ${{STATE.budget.spent.toFixed(2)}} ${{STATE.budget.currency}}` + (STATE.budget.cap > 0 ? ` / ${{STATE.budget.cap.toFixed(2)}}` : '');
  const bar = document.getElementById('budget-bar');
  bar.style.width = pct.toFixed(1) + '%';
  bar.classList.toggle('over', STATE.budget.cap > 0 && STATE.budget.spent > STATE.budget.cap);
  document.getElementById('exp-list').replaceChildren(...STATE.expenses.slice(0, 6).map(e =>
    mk('li', {{ className: 'item' }},
      mk('span', {{ className: 'badge b-normal' }}, e.category),
      mk('span', {{ className: 'title' }}, `${{Number(e.amount).toFixed(2)}} ${{e.currency}}`),
    )
  ));
}}
async function refresh() {{
  const q = ACTIVE_PROJECT ? ('?project=' + encodeURIComponent(ACTIVE_PROJECT)) : '';
  STATE = await api('/api/state' + q);
  render();
}}
document.getElementById('active-project').onchange = async (e) => {{
  ACTIVE_PROJECT = e.target.value;
  await refresh();
}};
document.getElementById('btn-search').onclick = async () => {{
  const q = document.getElementById('global-search').value.trim();
  if (!q) return;
  try {{
    const url = '/api/search?q=' + encodeURIComponent(q) + (ACTIVE_PROJECT ? '&project=' + encodeURIComponent(ACTIVE_PROJECT) : '');
    const res = await api(url);
    const nodes = [];
    res.memories.forEach(m => nodes.push(mk('li', {{ className: 'item' }}, mk('span', {{ className: 'badge b-normal' }}, 'memory'), mk('span', {{ className: 'title' }}, mk('strong', {{}}, m.title), ` — ${{m.content}}`))));
    res.tasks.forEach(t => nodes.push(mk('li', {{ className: 'item' }}, mk('span', {{ className: 'badge b-ok' }}, 'task'), mk('span', {{ className: 'title' }}, t.title))));
    res.notes.forEach(n => nodes.push(mk('li', {{ className: 'item' }}, mk('span', {{ className: 'badge b-low' }}, 'note'), mk('span', {{ className: 'title' }}, mk('strong', {{}}, n.title)))));
    (res.vault_notes || []).forEach(vn => nodes.push(mk('li', {{ className: 'item' }},
      mk('span', {{ className: 'badge b-ok' }}, 'vault'),
      mk('span', {{ className: 'title' }}, mk('strong', {{}}, vn.title), ` (${{vn.rel_path}})`),
      mk('button', {{ className: 'btn ghost sm', dataset: {{ openNote: vn.rel_path, noteTitle: vn.title }} }}, 'Open'),
    )));
    document.getElementById('search-results').replaceChildren(...(nodes.length ? nodes : [mk('li', {{ className: 'empty' }}, 'No matches.')]));
    document.getElementById('search-card').hidden = false;
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('btn-clear-search').onclick = () => {{ document.getElementById('search-card').hidden = true; }};
async function openVaultNote(ref, fallbackTitle = '') {{
  const reader = document.getElementById('vault-reader');
  const en = STATE && STATE.profile && STATE.profile.language === 'en';
  try {{
    const data = await api('/api/vault/read?ref=' + encodeURIComponent(ref));
    const n = data.note || data;
    const closeBtn = mk('button', {{ className: 'btn ghost sm', type: 'button' }}, en ? 'Close' : 'Kapat');
    closeBtn.onclick = () => {{ reader.hidden = true; }};
    const header = mk('div', {{ style: 'display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;flex-wrap:wrap' }},
      mk('div', {{ style: 'display:flex;gap:8px;align-items:center;flex-wrap:wrap' }},
        mk('span', {{ className: 'badge b-ok' }}, n.folder || 'root'),
        mk('strong', {{}}, n.title),
      ),
      closeBtn,
    );
    const tagRow = (n.tags || []).length
      ? mk('div', {{ style: 'margin-bottom:8px' }}, ...n.tags.map(tg => mk('span', {{ className: 'pill' }}, '#' + tg)))
      : null;
    const linkRow = (n.links || []).length
      ? mk('div', {{ style: 'margin-bottom:8px;display:flex;gap:6px;flex-wrap:wrap;align-items:center' }},
          mk('span', {{ className: 'sub' }}, en ? 'Links:' : 'Bağlantılar:'),
          ...n.links.map(lk => mk('button', {{ className: 'btn ghost sm', type: 'button', dataset: {{ openNote: lk, noteTitle: lk }} }}, `[[${{lk}}]]`)),
        )
      : null;
    const backRow = (n.backlinks || []).length
      ? mk('div', {{ style: 'margin-bottom:8px;display:flex;gap:6px;flex-wrap:wrap;align-items:center' }},
          mk('span', {{ className: 'sub' }}, en ? 'Backlinks:' : 'Geri bağlantılar:'),
          ...n.backlinks.map(bl => mk('button', {{ className: 'btn ghost sm', type: 'button', dataset: {{ openNote: bl.rel_path, noteTitle: bl.title }} }}, bl.title)),
        )
      : null;
    const area = mk('textarea', {{ id: 'vr-body' }});
    area.value = n.body || '';
    const saveBtn = mk('button', {{ className: 'btn ok sm', type: 'button' }}, en ? 'Save Changes' : 'Değişiklikleri Kaydet');
    saveBtn.onclick = async () => {{
      try {{
        await api('/api/vault/add', {{
          title: n.title,
          slug: n.slug,
          folder: n.folder || '',
          tags: n.tags || [],
          project: n.project || ACTIVE_PROJECT,
          body: area.value,
        }});
        showToast(en ? 'Vault note updated.' : 'Vault notu güncellendi.');
        await refresh();
        await openVaultNote(n.rel_path || n.slug, n.title);
      }} catch (err) {{ showToast(err.message); }}
    }};
    reader.replaceChildren(
      header,
      tagRow,
      linkRow,
      backRow,
      area,
      mk('div', {{ style: 'display:flex;justify-content:flex-end;margin-top:8px' }}, saveBtn),
    );
    reader.hidden = false;
  }} catch (_err) {{
    document.getElementById('vt-title').value = fallbackTitle || ref;
    document.getElementById('vt-body').focus();
    showToast(en ? 'Note does not exist yet — pre-filled title to create it.' : 'Not henüz yok — oluşturmak için başlık dolduruldu.');
  }}
}}
document.addEventListener('click', async (ev) => {{
  const t = ev.target;
  const openEl = t && t.closest ? t.closest('[data-open-note]') : null;
  try {{
    if (openEl) {{ await openVaultNote(openEl.getAttribute('data-open-note'), openEl.getAttribute('data-note-title') || ''); }}
    else if (t.dataset && t.dataset.done) {{ await api('/api/tasks/done', {{ id: Number(t.dataset.done) }}); await refresh(); }}
    else if (t.dataset && t.dataset.rmTask) {{ await api('/api/tasks/remove', {{ id: Number(t.dataset.rmTask) }}); await refresh(); }}
    else if (t.dataset && t.dataset.rmNote) {{ await api('/api/notes/remove', {{ id: Number(t.dataset.rmNote) }}); await refresh(); }}
    else if (t.dataset && t.dataset.archMem) {{ await api('/api/memories/archive', {{ id: Number(t.dataset.archMem) }}); await refresh(); }}
    else if (t.dataset && t.dataset.msId) {{ await api('/api/plans/milestone/status', {{ milestone_id: Number(t.dataset.msId), status: t.dataset.msNext }}); await refresh(); }}
    else if (t.dataset && t.dataset.msTask) {{ await api('/api/plans/milestone/to-task', {{ milestone_id: Number(t.dataset.msTask) }}); showToast('Milestone added to tasks.'); await refresh(); }}
    else if (t.dataset && t.dataset.apply) {{ await api('/api/evolve/apply', {{ id: t.dataset.apply }}); showToast('Applied + snapshot saved.'); await refresh(); }}
    else if (t.dataset && t.dataset.reject) {{ await api('/api/evolve/reject', {{ id: t.dataset.reject }}); await refresh(); }}
    else if (t.dataset && t.dataset.rollback) {{ await api('/api/evolve/rollback', {{ snapshot_id: t.dataset.rollback }}); showToast('Rolled back.'); await refresh(); }}
    else if (t.dataset && t.dataset.copy) {{ copyText(t.dataset.copy); }}
  }} catch (err) {{ showToast(err.message); }}
}});
document.getElementById('f-task').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    await api('/api/tasks/add', {{
      title: document.getElementById('task-title').value,
      project: document.getElementById('task-project').value || ACTIVE_PROJECT,
      due_date: document.getElementById('task-due').value,
      priority: document.getElementById('task-prio').value,
    }});
    e.target.reset(); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-memory').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    await api('/api/memories/add', {{
      title: document.getElementById('mem-title').value,
      kind: document.getElementById('mem-kind').value,
      content: document.getElementById('mem-content').value,
      project: ACTIVE_PROJECT,
    }});
    e.target.reset(); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-plan').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    const customKind = document.getElementById('plan-custom-kind').value.trim();
    const kind = customKind || document.getElementById('plan-kind').value;
    await api('/api/plans/create', {{
      title: document.getElementById('plan-title').value,
      kind,
      project: ACTIVE_PROJECT,
    }});
    e.target.reset(); showToast('Adaptive plan created.'); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-handoff').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    await api('/api/handoffs/create', {{
      title: document.getElementById('ho-title').value,
      project: ACTIVE_PROJECT,
      done_summary: document.getElementById('ho-done').value,
      next_steps: document.getElementById('ho-next').value,
      blockers: document.getElementById('ho-blockers').value,
    }});
    e.target.reset(); showToast('Handoff saved to SQLite + Vault.'); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-vault').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    const tags = document.getElementById('vt-tags').value.split(',').map(s => s.trim()).filter(Boolean);
    await api('/api/vault/add', {{
      title: document.getElementById('vt-title').value,
      body: document.getElementById('vt-body').value,
      tags,
      project: ACTIVE_PROJECT,
    }});
    e.target.reset(); showToast('Vault note saved.'); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('btn-vault-sync').onclick = async () => {{
  try {{
    const res = await api('/api/vault/sync', {{}});
    showToast(`Synced ${{res.synced_count}} plan(s) to vault.`); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-note').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    await api('/api/notes/add', {{
      title: document.getElementById('note-title').value,
      tag: document.getElementById('note-tag').value || 'genel',
      body: document.getElementById('note-body').value,
      project: ACTIVE_PROJECT,
    }});
    e.target.reset(); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-expense').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    await api('/api/expenses/add', {{ amount: Number(document.getElementById('exp-amt').value), category: document.getElementById('exp-cat').value }});
    e.target.reset(); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-profile').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    await api('/api/profile/update', {{
      name: document.getElementById('pf-name').value,
      language: document.getElementById('pf-lang').value,
      skill_level: document.getElementById('pf-level').value,
      domain: document.getElementById('pf-domain').value,
      tone: document.getElementById('pf-tone').value,
      budget_mode: document.getElementById('pf-budget').value,
      currency: document.getElementById('pf-currency').value,
    }});
    showToast('Profile saved.'); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-gate').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    const res = await api('/api/gate/scan', {{ path: document.getElementById('gate-path').value }});
    document.getElementById('gate-out').textContent = `${{res.passed ? 'PASS' : 'FAIL'}} • Score ${{res.score}}/100 • ${{res.scanned_files}} files • ${{res.findings.length}} findings`;
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('btn-suggest-links').onclick = async () => {{
  const text = document.getElementById('vt-body').value;
  const row = document.getElementById('vault-suggest-row');
  if (!text.trim()) {{ showToast('Type note text first.'); return; }}
  try {{
    const res = await api('/api/vault/suggest-links', {{ text }});
    const list = res.suggestions || [];
    if (!list.length) {{
      row.hidden = true;
      showToast('No matching vault notes to link.');
      return;
    }}
    row.replaceChildren(
      mk('span', {{ className: 'sub' }}, 'Link suggestions:'),
      ...list.map(s => {{
        const btn = mk('button', {{ className: 'btn ghost sm', type: 'button' }}, '+ ' + s.wikilink);
        btn.onclick = () => {{
          const inp = document.getElementById('vt-body');
          inp.value = (inp.value.trimEnd() + ' ' + s.wikilink).trim();
          btn.remove();
          if (!row.querySelector('button')) row.hidden = true;
        }};
        return btn;
      }}),
    );
    row.hidden = false;
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-onboarding').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    const res = await api('/api/onboarding/complete', {{
      name: document.getElementById('ob-name').value,
      language: document.getElementById('ob-lang').value,
      domain: document.getElementById('ob-domain').value,
      skill_level: document.getElementById('ob-level').value,
      budget_mode: document.getElementById('ob-budget').value,
    }});
    showToast(`Workspace ready! (${{res.created_proposals || 0}} tailored proposal(s))`);
    await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('btn-pulse-open').onclick = async () => {{
  try {{
    const q = ACTIVE_PROJECT ? ('?project=' + encodeURIComponent(ACTIVE_PROJECT)) : '';
    const res = await api('/api/pulse/open' + q);
    document.getElementById('pulse-prompt').textContent = res.eco_prompt || '';
    document.getElementById('pulse-card').hidden = false;
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('btn-copy-pulse').onclick = () => {{
  copyText(document.getElementById('pulse-prompt').textContent || '');
}};
document.getElementById('btn-close-pulse').onclick = () => {{
  document.getElementById('pulse-card').hidden = true;
}};
document.getElementById('btn-pulse').onclick = async () => {{
  try {{
    const res = await api('/api/pulse/close', {{ project: ACTIVE_PROJECT }});
    const h = res.handoff || {{}};
    showToast(`Pulse closed — Handoff #${{h.id || ''}} saved to Vault.`);
    await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('btn-analyze').onclick = async () => {{
  try {{
    const res = await api('/api/evolve/analyze', {{}});
    showToast(`Added ${{res.created}} proposal(s).`); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
if (localStorage.getItem('luma_theme') === 'light') document.body.classList.add('light');
document.getElementById('btn-theme').onclick = () => {{
  document.body.classList.toggle('light');
  localStorage.setItem('luma_theme', document.body.classList.contains('light') ? 'light' : 'dark');
}};
console.debug("way_of_avci · avci (avcomr) & Orbit");
(() => {{
  let buf = '';
  document.addEventListener('keydown', (ev) => {{
    const tag = (ev.target && ev.target.tagName) || '';
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    buf = (buf + (ev.key || '').toLowerCase()).slice(-4);
    if (buf === 'avci') {{
      showToast('way_of_avci — made by avci (avcomr) alongside Orbit. Gift for all beloved users.', 4200);
      buf = '';
    }}
  }});
}})();
refresh().catch(err => showToast(err.message));
</script>
</body>
</html>
"""


def create_server(port: int = 0) -> tuple[ThreadingHTTPServer, str, str]:
    csrf_token = secrets.token_urlsafe(24)

    class LumaHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _valid_host(self) -> bool:
            host = (self.headers.get("Host") or "").strip().lower()
            actual_port = self.server.server_address[1]
            allowed = {
                f"127.0.0.1:{actual_port}",
                f"localhost:{actual_port}",
                "127.0.0.1",
                "localhost",
            }
            return host in allowed

        def _valid_origin(self) -> bool:
            origin = (self.headers.get("Origin") or "").strip().lower()
            if not origin:
                return True
            actual_port = self.server.server_address[1]
            return origin in {
                f"http://127.0.0.1:{actual_port}",
                f"http://localhost:{actual_port}",
            }

        def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0 or length > 262144:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            obj = json.loads(raw) if raw else {}
            return obj if isinstance(obj, dict) else {}

        def _authorized(self, body: dict[str, Any] | None = None) -> bool:
            header_tok = self.headers.get("X-Luma-Token", "")
            body_tok = str((body or {}).get("token", ""))
            return secrets.compare_digest(header_tok or body_tok, csrf_token)

        def do_GET(self) -> None:
            if not self._valid_host():
                self._send_json({"error": "Forbidden: invalid Host header"}, 403)
                return
            parsed = urlparse(self.path)
            path = parsed.path
            if path in ("/", "/index.html"):
                body = render_app_html(csrf_token).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Security-Policy", CSP_HEADER)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path.startswith("/api/"):
                if not self._valid_origin() or not self._authorized():
                    self._send_json({"error": "Forbidden: invalid session token or origin"}, 403)
                    return
                qs = parse_qs(parsed.query)
                proj = (qs.get("project") or [""])[0]
                if path == "/api/state":
                    self._send_json(collect_state(proj))
                    return
                if path == "/api/search":
                    q = (qs.get("q") or [""])[0]
                    res = luma_memory.search_all(q, project=proj)
                    vnotes = luma_vault.list_vault_notes(query=q)
                    if proj:
                        vnotes = [v for v in vnotes if v.get("project") == proj]
                    res["vault_notes"] = vnotes[:15]
                    self._send_json(res)
                    return
                if path == "/api/pulse/open":
                    res = luma_vault.pulse_open(project=proj, profile=luma_profile.load_profile())
                    self._send_json({"ok": True, **res})
                    return
                if path == "/api/vault/read":
                    ref = (qs.get("ref") or [""])[0]
                    try:
                        note = luma_vault.read_vault_note(ref)
                        self._send_json({"ok": True, "note": note})
                    except ValueError as exc:
                        self._send_json({"error": str(exc)}, 400)
                    return
            self._send_json({"error": "Not found"}, 404)

        def do_POST(self) -> None:
            if not self._valid_host() or not self._valid_origin():
                self._send_json({"error": "Forbidden: invalid Host or Origin header"}, 403)
                return
            path = urlparse(self.path).path
            try:
                body = self._read_json()
            except ValueError:
                self._send_json({"error": "Invalid JSON"}, 400)
                return
            if not self._authorized(body):
                self._send_json({"error": "Forbidden: invalid CSRF token"}, 403)
                return

            try:
                if path == "/api/tasks/add":
                    title = str(body.get("title", "")).strip()
                    if not title:
                        raise ValueError("Task title cannot be empty.")
                    due = luma_life.validate_date(str(body.get("due_date", "") or ""))
                    prio = str(body.get("priority", "normal"))
                    if prio not in luma_life.VALID_PRIORITIES:
                        prio = "normal"
                    proj = str(body.get("project", "") or "").strip()
                    conn = luma_memory.get_conn()
                    cur = conn.execute(
                        "INSERT INTO tasks (title, due_date, priority, created_at, project) VALUES (?, ?, ?, ?, ?)",
                        (title, due, prio, luma_life.now_iso(), proj),
                    )
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/tasks/done":
                    conn = luma_memory.get_conn()
                    conn.execute(
                        "UPDATE tasks SET done = 1, completed_at = ? WHERE id = ?",
                        (luma_life.now_iso(), int(body["id"])),
                    )
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True})
                    return

                if path == "/api/tasks/remove":
                    conn = luma_memory.get_conn()
                    conn.execute("DELETE FROM tasks WHERE id = ?", (int(body["id"]),))
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True})
                    return

                if path == "/api/notes/add":
                    title = str(body.get("title", "")).strip()
                    if not title:
                        raise ValueError("Note title cannot be empty.")
                    proj = str(body.get("project", "") or "").strip()
                    conn = luma_memory.get_conn()
                    cur = conn.execute(
                        "INSERT INTO notes (title, body, tag, created_at, project) VALUES (?, ?, ?, ?, ?)",
                        (title, str(body.get("body", "")), str(body.get("tag", "genel")) or "genel", luma_life.now_iso(), proj),
                    )
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/notes/remove":
                    conn = luma_memory.get_conn()
                    conn.execute("DELETE FROM notes WHERE id = ?", (int(body["id"]),))
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True})
                    return

                if path == "/api/memories/add":
                    res = luma_memory.store_memory(
                        title=str(body.get("title", "")),
                        content=str(body.get("content", "")),
                        kind=str(body.get("kind", "fact")),
                        project=str(body.get("project", "")),
                        tags=str(body.get("tags", "")),
                        importance=int(body.get("importance", 3)),
                        source="web",
                    )
                    self._send_json({"ok": True, **res})
                    return

                if path == "/api/memories/archive":
                    res = luma_memory.archive_memory(int(body["id"]))
                    self._send_json(res)
                    return

                if path == "/api/plans/create":
                    plan = luma_plans.create_plan(
                        title=str(body.get("title", "")),
                        project=str(body.get("project", "")),
                        kind=str(body.get("kind", "")),
                        summary=str(body.get("summary", "")),
                        profile=luma_profile.load_profile(),
                        with_defaults=bool(body.get("with_defaults", True)),
                    )
                    self._send_json({"ok": True, "plan": plan})
                    return

                if path == "/api/plans/section":
                    plan = luma_plans.set_custom_section(
                        int(body["plan_id"]),
                        str(body.get("heading", "")),
                        str(body.get("content", "")),
                    )
                    self._send_json({"ok": True, "plan": plan})
                    return

                if path == "/api/plans/milestone/add":
                    ms = luma_plans.add_milestone(
                        int(body["plan_id"]),
                        str(body.get("title", "")),
                        code=str(body.get("code", "")),
                        deliverable=str(body.get("deliverable", "")),
                        due_date=str(body.get("due_date", "")),
                    )
                    self._send_json({"ok": True, "milestone": ms})
                    return

                if path == "/api/plans/milestone/status":
                    ms = luma_plans.set_milestone_status(int(body["milestone_id"]), str(body["status"]))
                    self._send_json({"ok": True, "milestone": ms})
                    return

                if path == "/api/plans/milestone/to-task":
                    res = luma_plans.milestone_to_task(int(body["milestone_id"]))
                    self._send_json(res)
                    return

                if path == "/api/handoffs/create":
                    res = luma_vault.create_handoff(
                        title=str(body.get("title", "")),
                        project=str(body.get("project", "")),
                        done_summary=str(body.get("done_summary", "")),
                        next_steps=str(body.get("next_steps", "")),
                        blockers=str(body.get("blockers", "")),
                        decisions=str(body.get("decisions", "")),
                        touched_files=str(body.get("touched_files", "")),
                    )
                    self._send_json({"ok": True, **res})
                    return

                if path == "/api/vault/add":
                    note = luma_vault.upsert_vault_note(
                        title=str(body.get("title", "")),
                        body=str(body.get("body", "")),
                        folder=str(body.get("folder", "")),
                        tags=[str(t) for t in (body.get("tags") or [])],
                        project=str(body.get("project", "")),
                        slug=str(body.get("slug", "")),
                    )
                    self._send_json({"ok": True, "note": note})
                    return

                if path == "/api/pulse/close":
                    res = luma_vault.pulse_close(
                        project=str(body.get("project", "")),
                        title=str(body.get("title", "")),
                        blockers=str(body.get("blockers", "")),
                        next_steps=str(body.get("next_steps", "")),
                        sync_plans=bool(body.get("sync_plans", True)),
                    )
                    self._send_json({"ok": True, **res})
                    return

                if path == "/api/vault/sync":
                    res = luma_vault.sync_plans_to_vault()
                    self._send_json({"ok": True, **res})
                    return

                if path == "/api/vault/suggest-links":
                    suggestions = luma_vault.suggest_wikilinks(
                        str(body.get("text", "")),
                        exclude_slug=str(body.get("exclude_slug", "")),
                    )
                    self._send_json({"ok": True, "suggestions": suggestions})
                    return

                if path == "/api/onboarding/complete":
                    lang = str(body.get("language", "tr"))
                    prof = luma_profile.init_profile(
                        name=str(body.get("name", "")),
                        language=lang,
                        skill_level=str(body.get("skill_level", "beginner")),
                        domain=str(body.get("domain", "general")),
                        tone=str(body.get("tone", "plain")),
                        budget_mode=str(body.get("budget_mode", "eco")),
                        currency=str(body.get("currency", "TRY")),
                    )
                    created = luma_evolve.analyze_and_propose(prof, luma_memory.db_path())
                    starter_plan = None
                    if not luma_plans.list_plans(limit=1):
                        starter_title = "Starter Plan" if lang == "en" else "Başlangıç Planı"
                        starter_plan = luma_plans.create_plan(
                            title=starter_title,
                            project="starter",
                            profile=prof,
                            with_defaults=True,
                        )
                        luma_vault.sync_plans_to_vault()
                    self._send_json({
                        "ok": True,
                        "profile": prof,
                        "created_proposals": len(created),
                        "starter_plan": starter_plan,
                    })
                    return

                if path == "/api/gate/scan":
                    res = luma_gate.scan_repo(Path(str(body.get("path", ""))))
                    self._send_json(res)
                    return

                if path == "/api/expenses/add":
                    amount = luma_life.validate_amount(float(body["amount"]), allow_zero=False)
                    category = str(body.get("category", "")).strip()
                    if not category:
                        raise ValueError("Category cannot be empty.")
                    conn = luma_memory.get_conn()
                    active_cur = luma_life.get_setting(conn, "currency", luma_life.DEFAULT_CURRENCY)
                    cur = conn.execute(
                        "INSERT INTO expenses (month, amount, currency, category, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (luma_life.current_month(), amount, active_cur, category, str(body.get("note", "")), luma_life.now_iso()),
                    )
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/budget/cap":
                    amount = luma_life.validate_amount(float(body["amount"]), allow_zero=True)
                    conn = luma_memory.get_conn()
                    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('monthly_cap', ?)", (str(amount),))
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True})
                    return

                if path == "/api/profile/update":
                    prof = luma_profile.init_profile(
                        name=str(body.get("name", "")),
                        language=str(body.get("language", "tr")),
                        skill_level=str(body.get("skill_level", "beginner")),
                        domain=str(body.get("domain", "general")),
                        tone=str(body.get("tone", "plain")),
                        budget_mode=str(body.get("budget_mode", "balanced")),
                        currency=str(body.get("currency", "TRY")),
                    )
                    self._send_json({"ok": True, "profile": prof})
                    return

                if path == "/api/profile/learn":
                    prof = luma_profile.add_learned_preference(str(body.get("rule", "")))
                    self._send_json({"ok": True, "profile": prof})
                    return

                if path == "/api/evolve/analyze":
                    created = luma_evolve.analyze_and_propose(luma_profile.load_profile(), luma_memory.db_path())
                    self._send_json({"ok": True, "created": len(created), "proposals": created})
                    return

                if path == "/api/evolve/apply":
                    res = luma_evolve.apply_proposal(str(body["id"]))
                    self._send_json({"ok": True, "result": res})
                    return

                if path == "/api/evolve/reject":
                    res = luma_evolve.reject_proposal(str(body["id"]))
                    self._send_json({"ok": True, "proposal": res})
                    return

                if path == "/api/evolve/rollback":
                    res = luma_evolve.rollback_snapshot(str(body["snapshot_id"]))
                    self._send_json({"ok": True, "result": res})
                    return

                self._send_json({"error": "Not found"}, 404)
            except (KeyError, ValueError) as exc:
                self._send_json({"error": str(exc)}, 400)

    server = ThreadingHTTPServer(("127.0.0.1", port), LumaHandler)
    actual_port = server.server_address[1]
    return server, f"http://127.0.0.1:{actual_port}", csrf_token


def serve(port: int = 0, open_browser: bool = True) -> int:
    server, url, _token = create_server(port=port)
    print(f"[OK] Luma OS running at {url} (local only, Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[OK] Luma OS stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve())
