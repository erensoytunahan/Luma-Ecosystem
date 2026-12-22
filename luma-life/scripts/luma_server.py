#!/usr/bin/env python3
"""Luma App — Live local-first interactive web app (127.0.0.1, Python stdlib only)."""

from __future__ import annotations

import datetime as dt
import json
import secrets
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import luma_evolve  # noqa: E402
import luma_life  # noqa: E402
import luma_profile  # noqa: E402

CSP_HEADER = (
    "default-src 'none'; "
    "style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'; "
    "connect-src 'self';"
)


def collect_state() -> dict[str, Any]:
    month = luma_life.current_month()
    profile = luma_profile.load_profile()
    conn = luma_life.get_conn()
    try:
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
    return {
        "today": today,
        "month": month,
        "profile": profile,
        "profile_exists": luma_profile.profile_exists(),
        "ai_tools": profile.get("ai_tools") or [],
        "starter_prompts": luma_profile.starter_prompts(profile),
        "tasks": tasks,
        "overdue_count": overdue,
        "notes": notes,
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
<title>Luma — Personal AI Workspace</title>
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
  .wrap {{ max-width:1120px; margin:0 auto; padding:24px 18px 64px; }}
  header {{ display:flex; justify-content:space-between; align-items:center; gap:12px; margin-bottom:20px; flex-wrap:wrap; }}
  h1 {{ margin:0; font-size:1.55rem; letter-spacing:-0.02em; }}
  .sub {{ color:var(--muted); font-size:0.88rem; }}
  .btn {{ background:var(--accent); color:#04101d; border:none; border-radius:9px; padding:8px 13px; font-weight:700; cursor:pointer; font-size:0.85rem; }}
  .btn.ghost {{ background:var(--surface); color:var(--text); border:1px solid var(--border); font-weight:600; }}
  .btn.ok {{ background:var(--ok); color:#052e16; }}
  .btn.danger {{ background:var(--danger); color:#fff; }}
  .btn.sm {{ padding:5px 9px; font-size:0.78rem; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:12px; margin-bottom:20px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:15px; }}
  .kpi .lbl {{ color:var(--muted); font-size:0.82rem; }}
  .kpi .val {{ font-size:1.5rem; font-weight:800; margin-top:4px; }}
  .grid {{ display:grid; grid-template-columns:1.2fr 0.8fr; gap:16px; }}
  @media(max-width:860px) {{ .grid {{ grid-template-columns:1fr; }} }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:18px; margin-bottom:16px; }}
  .card h2 {{ margin:0 0 12px; font-size:1.05rem; display:flex; justify-content:space-between; align-items:center; gap:8px; }}
  form.row {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px; }}
  input, select, textarea {{
    font:inherit; background:var(--surface); color:var(--text); border:1px solid var(--border);
    border-radius:8px; padding:8px 10px; font-size:0.88rem;
  }}
  input.grow {{ flex:1; min-width:160px; }}
  ul.list {{ list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:8px; }}
  li.item {{ display:flex; align-items:center; gap:8px; padding:9px 11px; border:1px solid var(--border); border-radius:10px; flex-wrap:wrap; }}
  li.item.done .title {{ text-decoration:line-through; color:var(--muted); }}
  .title {{ flex:1; min-width:140px; overflow-wrap:anywhere; }}
  .badge {{ font-size:0.7rem; text-transform:uppercase; font-weight:700; padding:2px 8px; border-radius:999px; }}
  .b-high {{ background:rgba(251,113,133,0.18); color:var(--danger); }}
  .b-normal {{ background:rgba(56,189,248,0.18); color:var(--accent); }}
  .b-low {{ background:rgba(148,163,184,0.2); color:var(--muted); }}
  .b-ok {{ background:rgba(52,211,153,0.18); color:var(--ok); }}
  .pill {{ display:inline-block; font-size:0.75rem; padding:3px 9px; border-radius:999px; border:1px solid var(--border); margin:2px 5px 2px 0; color:var(--accent); }}
  .prompt {{ padding:9px 11px; border:1px dashed var(--border); border-radius:9px; font-size:0.86rem; cursor:pointer; }}
  .prompt:hover {{ border-color:var(--accent); }}
  .empty {{ color:var(--muted); font-style:italic; font-size:0.88rem; }}
  .toast {{
    position:fixed; right:18px; bottom:18px; max-width:340px; padding:12px 14px;
    background:var(--card); color:var(--text); border:1px solid var(--accent);
    border-radius:10px; font-size:0.84rem; opacity:0; pointer-events:none; transition:opacity 0.2s;
  }}
  .toast.show {{ opacity:1; }}
  .bar-bg {{ width:100%; height:8px; background:var(--border); border-radius:999px; overflow:hidden; margin:8px 0 12px; }}
  .bar-fill {{ height:100%; background:var(--accent); }}
  .bar-fill.over {{ background:var(--danger); }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1 id="hdr-title">Luma</h1>
      <div class="sub" id="hdr-sub">Local Workspace</div>
    </div>
    <div style="display:flex;gap:8px;align-items:center">
      <button class="btn ghost" id="btn-analyze">Analyze &amp; Evolve</button>
      <button class="btn ghost" id="btn-theme">Theme</button>
    </div>
  </header>

  <section class="kpis" id="kpis"></section>

  <div class="grid">
    <div>
      <section class="card">
        <h2 id="h-tasks">Tasks</h2>
        <form class="row" id="f-task">
          <input class="grow" id="task-title" placeholder="New task..." required>
          <input type="date" id="task-due">
          <select id="task-prio"><option value="normal">normal</option><option value="high">high</option><option value="low">low</option></select>
          <button class="btn" type="submit" id="btn-add-task">Add</button>
        </form>
        <ul class="list" id="tasks-list"></ul>
      </section>

      <section class="card">
        <h2 id="h-notes">Notes</h2>
        <form class="row" id="f-note">
          <input class="grow" id="note-title" placeholder="Title..." required>
          <input id="note-tag" placeholder="tag" style="width:100px">
          <input class="grow" id="note-body" placeholder="Short note...">
          <button class="btn" type="submit" id="btn-add-note">Save</button>
        </form>
        <ul class="list" id="notes-list"></ul>
      </section>

      <section class="card">
        <h2 id="h-prompts">Quick Prompts</h2>
        <ul class="list" id="prompts-list"></ul>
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
          <input id="pf-currency" style="width:76px" placeholder="TRY">
          <button class="btn" type="submit" id="btn-save-profile">Save</button>
        </form>
        <div id="ai-tools"></div>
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
          <input type="number" step="0.01" id="exp-amt" placeholder="Amount" style="width:100px" required>
          <input class="grow" id="exp-cat" placeholder="Category" required>
          <button class="btn" type="submit" id="btn-add-exp">Add</button>
        </form>
        <ul class="list" id="exp-list"></ul>
      </section>
    </div>
  </div>
</div>

<div id="toast" class="toast" role="status" aria-live="polite"></div>
<script>
const TOKEN = {token_js};
let STATE = null;

function esc(s) {{
  return String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
}}
function showToast(msg, ms = 2600) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(window._lumaToast);
  window._lumaToast = setTimeout(() => el.classList.remove('show'), ms);
}}
async function api(path, body = null) {{
  const opts = body === null
    ? {{ method: 'GET' }}
    : {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json', 'X-Luma-Token': TOKEN }},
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
  }} else {{
    showToast('Copied!');
  }}
}}
function render() {{
  if (!STATE) return;
  const en = STATE.profile.language === 'en';
  document.documentElement.lang = en ? 'en' : 'tr';
  document.getElementById('hdr-title').textContent = en ? 'Luma — Live Workspace' : 'Luma — Canlı Çalışma Alanı';
  document.getElementById('hdr-sub').textContent = `${{STATE.today}} • ${{STATE.month}} • 127.0.0.1`;
  document.getElementById('btn-analyze').textContent = en ? 'Analyze & Evolve' : 'Analiz Et & Geliştir';
  document.getElementById('btn-theme').textContent = en ? 'Theme' : 'Tema';
  document.getElementById('h-tasks').textContent = en ? 'Tasks' : 'Görevler';
  document.getElementById('h-notes').textContent = en ? 'Notes' : 'Notlar';
  document.getElementById('h-prompts').textContent = en ? 'Quick Prompts (click to copy)' : 'Hızlı İstemler (tıkla kopyala)';
  document.getElementById('h-profile').textContent = en ? 'Profile & AI Tools' : 'Profil & AI Araçları';
  document.getElementById('h-inbox').textContent = (en ? 'Upgrade Inbox' : 'Geliştirme Kutusu') + ` (${{STATE.inbox.filter(x => x.status === 'pending').length}})`;
  document.getElementById('h-budget').textContent = (en ? 'Budget' : 'Bütçe') + ` (${{STATE.month}})`;

  const openCnt = STATE.tasks.filter(t => !t.done).length;
  const doneCnt = STATE.tasks.filter(t => t.done).length;
  const pendingCnt = STATE.inbox.filter(x => x.status === 'pending').length;
  const rem = STATE.budget.remaining === null ? (en ? 'Unlimited' : 'Limitsiz') : `${{STATE.budget.remaining.toFixed(2)}} ${{STATE.budget.currency}}`;
  document.getElementById('kpis').innerHTML = `
    <div class="kpi"><div class="lbl">${{en ? 'Open Tasks' : 'Açık Görev'}}</div><div class="val">${{openCnt}}</div></div>
    <div class="kpi"><div class="lbl">${{en ? 'Completed' : 'Tamamlanan'}}</div><div class="val">${{doneCnt}}</div></div>
    <div class="kpi"><div class="lbl">${{en ? 'Pending Upgrades' : 'Bekleyen Öneri'}}</div><div class="val">${{pendingCnt}}</div></div>
    <div class="kpi"><div class="lbl">${{en ? 'Budget Remaining' : 'Kalan Bütçe'}}</div><div class="val">${{esc(rem)}}</div></div>`;

  const tl = document.getElementById('tasks-list');
  tl.innerHTML = STATE.tasks.length ? STATE.tasks.map(t => `
    <li class="item ${{t.done ? 'done' : ''}}">
      <span class="badge b-${{esc(t.priority)}}">${{esc(t.priority)}}</span>
      <span class="title">${{esc(t.title)}} ${{t.due_date ? `<span class="sub">(${{esc(t.due_date)}})</span>` : ''}}</span>
      ${{!t.done ? `<button class="btn ok sm" data-done="${{t.id}}">✓</button>` : ''}}
      <button class="btn ghost sm" data-rm-task="${{t.id}}">✕</button>
    </li>`).join('') : `<li class="empty">${{en ? 'No tasks yet.' : 'Henüz görev yok.'}}</li>`;

  const nl = document.getElementById('notes-list');
  nl.innerHTML = STATE.notes.length ? STATE.notes.map(n => `
    <li class="item">
      <span class="badge b-ok">${{esc(n.tag)}}</span>
      <span class="title"><strong>${{esc(n.title)}}</strong>${{n.body ? `<div class="sub">${{esc(n.body)}}</div>` : ''}}</span>
      <button class="btn ghost sm" data-rm-note="${{n.id}}">✕</button>
    </li>`).join('') : `<li class="empty">${{en ? 'No notes yet.' : 'Henüz not yok.'}}</li>`;

  document.getElementById('prompts-list').innerHTML = STATE.starter_prompts.map(p =>
    `<li class="prompt" data-copy="${{esc(p)}}">${{esc(p)}}</li>`).join('');

  document.getElementById('pf-name').value = STATE.profile.name || '';
  document.getElementById('pf-lang').value = STATE.profile.language || 'tr';
  document.getElementById('pf-level').value = STATE.profile.skill_level || 'beginner';
  document.getElementById('pf-domain').value = ['general','software','game-dev','biochemistry','journalism','student'].includes(STATE.profile.domain) ? STATE.profile.domain : 'general';
  document.getElementById('pf-tone').value = STATE.profile.tone || 'plain';
  document.getElementById('pf-currency').value = STATE.profile.currency || 'TRY';
  document.getElementById('ai-tools').innerHTML = STATE.ai_tools.length
    ? STATE.ai_tools.map(t => `<span class="pill">${{esc(t)}}</span>`).join('')
    : `<span class="empty">${{en ? 'No AI tools detected.' : 'Algılanan AI aracı yok.'}}</span>`;

  const ib = document.getElementById('inbox-list');
  ib.innerHTML = STATE.inbox.length ? STATE.inbox.slice(0, 8).map(item => `
    <li class="item">
      <span class="badge b-${{item.status === 'applied' ? 'ok' : (item.status === 'rejected' ? 'low' : 'normal')}}">${{esc(item.status)}}</span>
      <span class="title"><strong>${{esc(item.title)}}</strong><div class="sub">${{esc(item.summary)}}</div></span>
      ${{item.status === 'pending' ? `<button class="btn ok sm" data-apply="${{esc(item.id)}}">${{en ? 'Apply' : 'Uygula'}}</button><button class="btn ghost sm" data-reject="${{esc(item.id)}}">✕</button>` : ''}}
      ${{item.status === 'applied' && item.snapshot_id ? `<button class="btn danger sm" data-rollback="${{esc(item.snapshot_id)}}">${{en ? 'Rollback' : 'Geri Al'}}</button>` : ''}}
    </li>`).join('') : `<li class="empty">${{en ? 'Click "Analyze & Evolve" to generate tailored upgrades.' : 'Sana özel öneriler için "Analiz Et & Geliştir" butonuna tıkla.'}}</li>`;

  const pct = STATE.budget.cap > 0 ? Math.min(100, (STATE.budget.spent / STATE.budget.cap) * 100) : 0;
  document.getElementById('budget-meta').textContent = `${{en ? 'Spent' : 'Harcanan'}}: ${{STATE.budget.spent.toFixed(2)}} ${{STATE.budget.currency}}` + (STATE.budget.cap > 0 ? ` / ${{STATE.budget.cap.toFixed(2)}}` : '');
  const bar = document.getElementById('budget-bar');
  bar.style.width = pct.toFixed(1) + '%';
  bar.classList.toggle('over', STATE.budget.cap > 0 && STATE.budget.spent > STATE.budget.cap);

  document.getElementById('exp-list').innerHTML = STATE.expenses.slice(0, 8).map(e => `
    <li class="item"><span class="badge b-normal">${{esc(e.category)}}</span><span class="title">${{Number(e.amount).toFixed(2)}} ${{esc(e.currency)}}</span></li>`).join('');
}}
async function refresh() {{
  STATE = await api('/api/state');
  render();
}}
document.addEventListener('click', async (ev) => {{
  const t = ev.target;
  try {{
    if (t.dataset.done) {{ await api('/api/tasks/done', {{ id: Number(t.dataset.done) }}); await refresh(); }}
    else if (t.dataset.rmTask) {{ await api('/api/tasks/remove', {{ id: Number(t.dataset.rmTask) }}); await refresh(); }}
    else if (t.dataset.rmNote) {{ await api('/api/notes/remove', {{ id: Number(t.dataset.rmNote) }}); await refresh(); }}
    else if (t.dataset.apply) {{ await api('/api/evolve/apply', {{ id: t.dataset.apply }}); showToast('Upgrade applied + snapshot saved.'); await refresh(); }}
    else if (t.dataset.reject) {{ await api('/api/evolve/reject', {{ id: t.dataset.reject }}); await refresh(); }}
    else if (t.dataset.rollback) {{ await api('/api/evolve/rollback', {{ snapshot_id: t.dataset.rollback }}); showToast('Snapshot restored.'); await refresh(); }}
    else if (t.dataset.copy) {{ copyText(t.dataset.copy); }}
  }} catch (err) {{ showToast(err.message); }}
}});
document.getElementById('f-task').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    await api('/api/tasks/add', {{ title: document.getElementById('task-title').value, due_date: document.getElementById('task-due').value, priority: document.getElementById('task-prio').value }});
    e.target.reset(); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('f-note').onsubmit = async (e) => {{
  e.preventDefault();
  try {{
    await api('/api/notes/add', {{ title: document.getElementById('note-title').value, tag: document.getElementById('note-tag').value || 'genel', body: document.getElementById('note-body').value }});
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
      currency: document.getElementById('pf-currency').value,
    }});
    showToast('Profile saved.'); await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
document.getElementById('btn-analyze').onclick = async () => {{
  try {{
    const res = await api('/api/evolve/analyze', {{}});
    showToast(`Added ${{res.created}} tailored proposal(s).`); await refresh();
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

        def _authorized(self, body: dict[str, Any]) -> bool:
            header_tok = self.headers.get("X-Luma-Token", "")
            body_tok = str(body.get("token", ""))
            return secrets.compare_digest(header_tok or body_tok, csrf_token)

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                body = render_app_html(csrf_token).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Security-Policy", CSP_HEADER)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/api/state":
                self._send_json(collect_state())
                return
            self._send_json({"error": "Not found"}, 404)

        def do_POST(self) -> None:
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
                    conn = luma_life.get_conn()
                    cur = conn.execute(
                        "INSERT INTO tasks (title, due_date, priority, created_at) VALUES (?, ?, ?, ?)",
                        (title, due, prio, luma_life.now_iso()),
                    )
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/tasks/done":
                    conn = luma_life.get_conn()
                    conn.execute(
                        "UPDATE tasks SET done = 1, completed_at = ? WHERE id = ?",
                        (luma_life.now_iso(), int(body["id"])),
                    )
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True})
                    return

                if path == "/api/tasks/remove":
                    conn = luma_life.get_conn()
                    conn.execute("DELETE FROM tasks WHERE id = ?", (int(body["id"]),))
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True})
                    return

                if path == "/api/notes/add":
                    title = str(body.get("title", "")).strip()
                    if not title:
                        raise ValueError("Note title cannot be empty.")
                    conn = luma_life.get_conn()
                    cur = conn.execute(
                        "INSERT INTO notes (title, body, tag, created_at) VALUES (?, ?, ?, ?)",
                        (title, str(body.get("body", "")), str(body.get("tag", "genel")) or "genel", luma_life.now_iso()),
                    )
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/notes/remove":
                    conn = luma_life.get_conn()
                    conn.execute("DELETE FROM notes WHERE id = ?", (int(body["id"]),))
                    conn.commit()
                    conn.close()
                    self._send_json({"ok": True})
                    return

                if path == "/api/expenses/add":
                    amount = luma_life.validate_amount(float(body["amount"]), allow_zero=False)
                    category = str(body.get("category", "")).strip()
                    if not category:
                        raise ValueError("Category cannot be empty.")
                    conn = luma_life.get_conn()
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
                    conn = luma_life.get_conn()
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
                        currency=str(body.get("currency", "TRY")),
                    )
                    self._send_json({"ok": True, "profile": prof})
                    return

                if path == "/api/profile/learn":
                    prof = luma_profile.add_learned_preference(str(body.get("rule", "")))
                    self._send_json({"ok": True, "profile": prof})
                    return

                if path == "/api/evolve/analyze":
                    created = luma_evolve.analyze_and_propose(luma_profile.load_profile(), luma_life.db_path())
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
    print(f"[OK] Luma App running at {url} (local only, Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[OK] Luma App stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve())
