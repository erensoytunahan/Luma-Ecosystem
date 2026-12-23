#!/usr/bin/env python3
"""Luma Web App UI — Hardened, zero-dependency HTML/CSS/JS renderer (strictly zero innerHTML)."""

from __future__ import annotations

import json

CSP_HEADER = (
    "default-src 'none'; "
    "style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'; "
    "connect-src 'self';"
)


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
  .tabs {{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:16px; border-bottom:1px solid var(--border); padding-bottom:10px; }}
  .tab-btn {{ background:var(--surface); color:var(--muted); border:1px solid var(--border); border-radius:999px; padding:6px 14px; font-weight:700; font-size:0.82rem; cursor:pointer; }}
  .tab-btn.active {{ background:var(--accent); color:#04101d; border-color:var(--accent); }}
  .cmd-backdrop {{ position:fixed; inset:0; background:rgba(2,6,23,0.72); display:flex; align-items:flex-start; justify-content:center; padding-top:11vh; z-index:120; }}
  .cmd-backdrop[hidden] {{ display:none; }}
  .cmd-box {{ width:min(620px,92vw); background:var(--card); border:1px solid var(--accent); border-radius:14px; padding:16px; box-shadow:0 24px 60px rgba(0,0,0,0.45); }}
  .cmd-results {{ margin-top:10px; max-height:320px; overflow:auto; display:flex; flex-direction:column; gap:6px; }}
  .cmd-item {{ padding:8px 10px; border:1px solid var(--border); border-radius:9px; cursor:pointer; font-size:0.84rem; }}
  .cmd-item:hover {{ border-color:var(--accent); background:var(--surface); }}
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
      <button class="btn ghost" id="btn-cmd-k" type="button">Search (⌘K)</button>
      <button class="btn ghost" id="btn-theme">Theme</button>
    </div>
  </header>

  <div class="toolbar">
    <select id="active-project"><option value="">All projects</option></select>
    <input class="grow" id="global-search" placeholder="Search memories, tasks, notes (Turkish &amp; symbols OK)...">
    <button class="btn ghost" id="btn-search">Search</button>
    <span class="sub" id="search-mode-pill"></span>
  </div>

  <nav class="tabs" role="tablist" aria-label="Workspace Tabs">
    <button class="tab-btn active" type="button" role="tab" id="tab-all" data-tab="all">All</button>
    <button class="tab-btn" type="button" role="tab" id="tab-today" data-tab="today">Today &amp; Pulse</button>
    <button class="tab-btn" type="button" role="tab" id="tab-plans" data-tab="plans">Plans</button>
    <button class="tab-btn" type="button" role="tab" id="tab-vault" data-tab="vault">Not Defterim (Vault)</button>
    <button class="tab-btn" type="button" role="tab" id="tab-writing" data-tab="writing">Yazı &amp; Tarzım</button>
    <button class="tab-btn" type="button" role="tab" id="tab-evolve" data-tab="evolve">Gelişim Önerileri</button>
  </nav>

  <section class="card" id="quick-prompts-card">
    <h2><span id="h-quick-prompts">Hazır Görev Kartları — 1 Tıkla Kopyala</span></h2>
    <div class="sub" id="sub-quick-prompts" style="margin-bottom:8px">Yapay zekâya ne yazacağını düşünme: bir karta tıkla, panoya kopyalansın ve sohbete yapıştır.</div>
    <div id="quick-prompts-grid" style="display:flex;gap:8px;flex-wrap:wrap"></div>
  </section>

  <section class="card" id="writing-voice-card">
    <h2><span id="h-writing-voice">Yazı Kontrolü &amp; Yazım Tarzım</span></h2>
    <div class="sub" id="sub-writing-voice" style="margin-bottom:10px">Metnini otomatik yeniden yazmaz; klişeleri, kaynaksız iddiaları ve kendi tarzından sapmaları satır numaralı gösterir.</div>
    <div class="row" style="align-items:flex-start">
      <textarea id="ed-text" class="grow" rows="4" placeholder="Kontrol etmek istediğin rapor, ödev veya yazı metnini buraya yapıştır..." style="width:100%;padding:10px;border-radius:10px;border:1px solid var(--border);background:var(--surface);color:var(--text);font-family:inherit"></textarea>
    </div>
    <div class="row" style="margin-top:6px">
      <select id="ed-mode">
        <option value="academic">Akademik / Rapor</option>
        <option value="general">Genel</option>
      </select>
      <select id="ed-voice">
        <option value="">Tarz kıyası yok</option>
        <option value="default">Genel tarzım (default)</option>
        <option value="academic">Akademik tarzım (academic)</option>
        <option value="work">İş tarzım (work)</option>
      </select>
      <button class="btn ok" id="btn-ed-check" type="button">Yazıyı Kontrol Et</button>
    </div>
    <div id="ed-results" class="sub" style="margin-top:8px"></div>
    <hr style="border:none;border-top:1px solid var(--border);margin:14px 0">
    <div class="sub" id="sub-vc-intro" style="margin-bottom:8px">Yazım Tarzım: Kendi eski bir yazını yapıştır; Luma ham metni saklamadan yalnızca stil ölçülerini öğrenir.</div>
    <div class="row" style="align-items:flex-start">
      <textarea id="vc-sample" class="grow" rows="3" placeholder="Kendi yazdığın en az 20 kelimelik bir örnek metin yapıştır..." style="width:100%;padding:10px;border-radius:10px;border:1px solid var(--border);background:var(--surface);color:var(--text);font-family:inherit"></textarea>
    </div>
    <div class="row" style="margin-top:6px">
      <select id="vc-style">
        <option value="default">default</option>
        <option value="academic">academic</option>
        <option value="work">work</option>
      </select>
      <button class="btn" id="btn-vc-learn" type="button">Tarzımı Öğren</button>
      <button class="btn ghost" id="btn-vc-copy" type="button">Tarz Kartını Kopyala</button>
    </div>
    <pre id="vc-card-out" class="sub" style="margin:8px 0 0;white-space:pre-wrap;font-family:ui-monospace,SFMono-Regular,Menlo,monospace"></pre>
  </section>

  <section class="card" id="weekly-rd-card">
    <h2><span>Weekly Auto-R&amp;D &amp; Friction Loop</span>
      <span style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <label class="sub" style="display:flex;gap:5px;align-items:center;cursor:pointer">
          <input type="checkbox" id="weekly-rd-auto"> Safe auto-upgrade
        </label>
        <button class="btn ok sm" id="weekly-rd-btn" type="button">Run Weekly R&amp;D</button>
      </span>
    </h2>
    <div class="sub" id="weekly-rd-status">Tracks recurring friction (2+ sessions) and writes a personalized weekly dossier to vault/weekly/.</div>
    <ul class="list" id="friction-candidates-list" style="margin-top:10px"></ul>
  </section>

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
  if (typeof renderUxI18n === 'function') renderUxI18n(en);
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
const TAB_MAP = {{
  today: ['pulse-card', 'onboarding-card'],
  plans: ['weekly-rd-card'],
  vault: [],
  evolve: ['weekly-rd-card'],
}};
const applyTab = (tab) => {{
  const t = tab || 'all';
  localStorage.setItem('luma_active_tab', t);
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === t));
  const showAll = (t === 'all');
  const wr = document.getElementById('weekly-rd-card');
  if (wr) wr.hidden = !(showAll || t === 'evolve' || t === 'plans');
  const wvc = document.getElementById('writing-voice-card');
  if (wvc) wvc.hidden = !(showAll || t === 'writing');
  const qpc = document.getElementById('quick-prompts-card');
  if (qpc) qpc.hidden = !(showAll || t === 'writing' || t === 'today');
  if (t === 'vault') {{
    const vr = document.getElementById('vault-card') || document.querySelector('#vault-graph');
    if (vr && vr.scrollIntoView) vr.scrollIntoView({{behavior:'smooth', block:'start'}});
  }} else if (t === 'plans') {{
    const pc = document.getElementById('plans-card') || document.querySelector('#plans-list');
    if (pc && pc.scrollIntoView) pc.scrollIntoView({{behavior:'smooth', block:'start'}});
  }} else if (t === 'writing' && wvc && wvc.scrollIntoView) {{
    wvc.scrollIntoView({{behavior:'smooth', block:'start'}});
  }}
}};
document.querySelectorAll('.tab-btn').forEach(b => b.onclick = () => applyTab(b.dataset.tab));
applyTab(localStorage.getItem('luma_active_tab') || 'all');

const renderQuickCards = (en) => {{
  const grid = document.getElementById('quick-prompts-grid');
  if (!grid) return;
  const cards = en ? [
    ['Morning Brief', 'Run Luma pulse open; summarize yesterday\'s handoff, overdue tasks, and today\'s top 3 priorities.'],
    ['Review My Report', 'Review this draft like an editor without auto-rewriting: list clichés and unsourced claims with line numbers.'],
    ['Write in My Voice', 'First read luma_voice_card for my style, then draft from my notes matching my sentence rhythm.'],
    ['Explain from Scratch', 'Explain this topic without jargon using one everyday analogy, then ask 3 quick recall questions.'],
    ['Close Session', 'Save today\'s progress via Luma pulse close into a handoff note and sync active plans.'],
    ['Weekly R&D', 'Read luma_evolve_brief for the last 14 days and propose one lightweight tailored improvement.'],
  ] : [
    ['Sabah Özeti', 'Luma pulse open çalıştır; dünkü devir notunu, geciken görevleri ve bugünün ilk 3 adımını sade anlat.'],
    ['Raporumu Denetle', 'Bu taslağı metni otomatik yeniden yazmadan editör gibi incele: klişeleri ve kaynaksız iddiaları satır numaralı listele.'],
    ['Kendi Tarzımda Yaz', 'Önce luma_voice_card ile yazım tarzımı oku; ardından vereceğim notlardan benim cümle ritmime uygun bir taslak öner.'],
    ['Sıfırdan Anlat', 'Bu konuyu teknik terim kullanmadan günlük bir benzetmeyle 5 dakikada anlat ve sonunda 3 küçük pekiştirme sorusu sor.'],
    ['Oturumu Kapat', 'Bugün yaptığımız işi Luma pulse close ile devir notuna yaz ve planları not defterime eşitle.'],
    ['Haftalık Gelişim', 'luma_evolve_brief ile son 14 günümü özetle ve işime özel tek bir hafif iyileştirme önerisi hazırla.'],
  ];
  grid.replaceChildren();
  cards.forEach(([label, prompt]) => {{
    const b = mk('button', 'btn ghost sm', label);
    b.type = 'button';
    b.onclick = async () => {{
      try {{
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          await navigator.clipboard.writeText(prompt);
        }}
        showToast((en ? 'Copied: ' : 'Kopyalandı: ') + label);
      }} catch (_e) {{
        showToast(prompt, 5000);
      }}
    }};
    grid.appendChild(b);
  }});
}};

const renderUxI18n = (en) => {{
  const setTxt = (id, tr, eng) => {{ const el = document.getElementById(id); if (el) el.textContent = en ? eng : tr; }};
  setTxt('tab-all', 'Tümü', 'All');
  setTxt('tab-today', 'Bugün & Nabız', 'Today & Pulse');
  setTxt('tab-plans', 'Planlar', 'Plans');
  setTxt('tab-vault', 'Not Defterim (Vault)', 'Notes (Vault)');
  setTxt('tab-writing', 'Yazı & Tarzım', 'Writing & Voice');
  setTxt('tab-evolve', 'Gelişim Önerileri', 'Evolve & R&D');
  setTxt('h-quick-prompts', 'Hazır Görev Kartları — 1 Tıkla Kopyala', 'Quick Task Cards — 1-Click Copy');
  setTxt('sub-quick-prompts', 'Yapay zekâya ne yazacağını düşünme: bir karta tıkla, panoya kopyalansın ve sohbete yapıştır.', 'Skip prompt stress: click a card to copy it straight into your AI chat.');
  setTxt('h-writing-voice', 'Yazı Kontrolü & Yazım Tarzım', 'Writing Check & My Voice');
  setTxt('sub-writing-voice', 'Metnini otomatik yeniden yazmaz; klişeleri, kaynaksız iddiaları ve kendi tarzından sapmaları satır numaralı gösterir.', 'Read-only check: flags clichés, unsourced claims, and voice drift with line numbers (never auto-rewrites).');
  setTxt('sub-vc-intro', 'Yazım Tarzım: Kendi eski bir yazını yapıştır; Luma ham metni saklamadan yalnızca stil ölçülerini öğrenir.', 'My Voice: Paste a past sample of your own writing; Luma stores only numerical style metrics (no raw text).');
  setTxt('btn-ed-check', 'Yazıyı Kontrol Et', 'Check Writing');
  setTxt('btn-vc-learn', 'Tarzımı Öğren', 'Learn My Voice');
  setTxt('btn-vc-copy', 'Tarz Kartını Kopyala', 'Copy Voice Card');
  const edText = document.getElementById('ed-text');
  if (edText) edText.placeholder = en ? 'Paste a report, essay, or draft to check...' : 'Kontrol etmek istediğin rapor, ödev veya yazı metnini buraya yapıştır...';
  const vcSample = document.getElementById('vc-sample');
  if (vcSample) vcSample.placeholder = en ? 'Paste at least 20 words of your own writing...' : 'Kendi yazdığın en az 20 kelimelik bir örnek metin yapıştır...';
  const edMode = document.getElementById('ed-mode');
  if (edMode && edMode.options.length >= 2) {{
    edMode.options[0].text = en ? 'Academic / Report' : 'Akademik / Rapor';
    edMode.options[1].text = en ? 'General' : 'Genel';
  }}
  const edVoice = document.getElementById('ed-voice');
  if (edVoice && edVoice.options.length >= 4) {{
    edVoice.options[0].text = en ? 'No voice comparison' : 'Tarz kıyası yok';
    edVoice.options[1].text = en ? 'Default style (default)' : 'Genel tarzım (default)';
    edVoice.options[2].text = en ? 'Academic style (academic)' : 'Akademik tarzım (academic)';
    edVoice.options[3].text = en ? 'Work style (work)' : 'İş tarzım (work)';
  }}
  renderQuickCards(en);
}};
renderUxI18n(false);

const btnEdCheck = document.getElementById('btn-ed-check');
if (btnEdCheck) btnEdCheck.onclick = async () => {{
  const out = document.getElementById('ed-results');
  const en = !!(typeof STATE !== 'undefined' && STATE && STATE.profile && STATE.profile.language === 'en');
  try {{
    const text = (document.getElementById('ed-text') || {{}}).value || '';
    const mode = (document.getElementById('ed-mode') || {{}}).value || 'academic';
    const voice = (document.getElementById('ed-voice') || {{}}).value || '';
    const res = await api('/api/editorial/check', {{text, mode, lang: 'auto', voice_style: voice}});
    if (!out) return;
    out.replaceChildren();
    out.appendChild(mk('div', 'sub', en ? `Score: ${{res.score}}/100 (${{res.verdict}}) — Findings: ${{res.counts.total}}` : `Puan: ${{res.score}}/100 (${{res.verdict}}) — Bulgu: ${{res.counts.total}}`));
    const items = res.findings || [];
    if (!items.length) {{
      out.appendChild(mk('div', 'sub', en ? 'No clichés, unsourced claims, or voice drift found.' : 'Belirgin klişe, kaynaksız iddia veya stil sapması bulunmadı.'));
      return;
    }}
    const ul = mk('ul', 'list');
    items.forEach(f => {{
      const li = mk('li', 'item');
      li.appendChild(mk('span', 'badge ' + (f.severity === 'high' ? 'b-high' : ''), f.severity));
      li.appendChild(mk('span', 'title', `${{en ? 'L' : 'S'}}${{f.line}} · ${{f.code}}: ${{f.message}}`));
      ul.appendChild(li);
    }});
    out.appendChild(ul);
  }} catch (err) {{ showToast(err.message); }}
}};

const btnVcLearn = document.getElementById('btn-vc-learn');
if (btnVcLearn) btnVcLearn.onclick = async () => {{
  const en = !!(typeof STATE !== 'undefined' && STATE && STATE.profile && STATE.profile.language === 'en');
  try {{
    const text = (document.getElementById('vc-sample') || {{}}).value || '';
    const style = (document.getElementById('vc-style') || {{}}).value || 'default';
    const res = await api('/api/voice/learn', {{text, style, lang: 'auto'}});
    const m = (res.profile && res.profile.metrics) || {{}};
    const out = document.getElementById('vc-card-out');
    if (out) out.textContent = en
      ? `Learned (${{style}}): avg ${{m.avg_sentence_words || 0}} words/sentence, stdev ${{m.sentence_stdev || 0}}, bullets ${{Math.round((m.bullet_line_ratio || 0) * 100)}}%`
      : `Öğrenildi (${{style}}): ort. ${{m.avg_sentence_words || 0}} kelime/cümle, sapma ${{m.sentence_stdev || 0}}, madde oranı %${{Math.round((m.bullet_line_ratio || 0) * 100)}}`;
    showToast(en ? 'Voice DNA updated (no raw text stored).' : 'Yazım tarzı güncellendi (ham metin saklanmadı).');
  }} catch (err) {{ showToast(err.message); }}
}};

const btnVcCopy = document.getElementById('btn-vc-copy');
if (btnVcCopy) btnVcCopy.onclick = async () => {{
  const en = !!(typeof STATE !== 'undefined' && STATE && STATE.profile && STATE.profile.language === 'en');
  try {{
    const style = (document.getElementById('vc-style') || {{}}).value || 'default';
    const resp = await fetch('/api/voice/card?style=' + encodeURIComponent(style), {{headers:{{'X-Luma-Token': TOKEN}}}});
    const data = await resp.json();
    const out = document.getElementById('vc-card-out');
    if (!data.found) {{
      if (out) out.textContent = en ? `No sample learned yet for style (${{style}}).` : `Bu stil (${{style}}) için henüz örnek öğrenilmedi.`;
      return;
    }}
    if (out) out.textContent = data.card_text || '';
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      await navigator.clipboard.writeText(data.card_text || '');
    }}
    showToast(en ? 'Voice card copied to clipboard.' : 'Tarz kartı panoya kopyalandı.');
  }} catch (err) {{ showToast(err.message); }}
}};

const loadFrictionCandidates = async () => {{
  const ul = document.getElementById('friction-candidates-list');
  if (!ul) return;
  try {{
    const proj = (document.getElementById('active-project') || {{}}).value || '';
    const res = await fetch('/api/friction/candidates?project=' + encodeURIComponent(proj), {{headers:{{'X-Luma-Token': TOKEN}}}});
    if (!res.ok) return;
    const data = await res.json();
    const items = data.candidates || [];
    ul.replaceChildren();
    if (!items.length) {{
      ul.appendChild(mk('li', 'empty', 'No recurring friction candidates yet (2+ distinct sessions triggers R&D).'));
      return;
    }}
    items.forEach(c => {{
      const li = mk('li', 'item');
      li.appendChild(mk('span', 'badge b-high', c.status || 'candidate'));
      li.appendChild(mk('span', 'title', `${{c.project || 'global'}} / ${{c.fingerprint}} (${{c.session_count}} sess, ${{c.total_minutes_lost || 0}} min)`));
      ul.appendChild(li);
    }});
  }} catch (_e) {{}}
}};
const wrBtn = document.getElementById('weekly-rd-btn');
if (wrBtn) wrBtn.onclick = async () => {{
  try {{
    const proj = (document.getElementById('active-project') || {{}}).value || '';
    const auto = !!(document.getElementById('weekly-rd-auto') || {{}}).checked;
    const res = await api('/api/pulse/weekly', {{project: proj, auto_apply_safe: auto}});
    const st = document.getElementById('weekly-rd-status');
    if (st) st.textContent = `${{res.week}}: ${{res.coach_summary}} -> ${{res.vault_rel_path}}`;
    showToast(`Weekly R&D saved: ${{res.vault_rel_path}}`);
    await loadFrictionCandidates();
    await refresh();
  }} catch (err) {{ showToast(err.message); }}
}};
loadFrictionCandidates();

const cmdModal = document.getElementById('cmd-palette');
const cmdInput = document.getElementById('cmd-input');
const cmdResults = document.getElementById('cmd-results');
const openCmd = () => {{ if (cmdModal) {{ cmdModal.hidden = false; cmdInput.value = ''; cmdResults.replaceChildren(); cmdInput.focus(); }} }};
const closeCmd = () => {{ if (cmdModal) cmdModal.hidden = true; }};
const btnCmd = document.getElementById('btn-cmd-k');
if (btnCmd) btnCmd.onclick = openCmd;
const btnCmdClose = document.getElementById('cmd-close');
if (btnCmdClose) btnCmdClose.onclick = closeCmd;
document.addEventListener('keydown', (ev) => {{
  if ((ev.metaKey || ev.ctrlKey) && (ev.key || '').toLowerCase() === 'k') {{
    ev.preventDefault();
    if (cmdModal && cmdModal.hidden) openCmd(); else closeCmd();
  }} else if (ev.key === 'Escape' && cmdModal && !cmdModal.hidden) {{
    closeCmd();
  }}
}});
if (cmdInput) cmdInput.addEventListener('input', async () => {{
  const q = cmdInput.value.trim();
  cmdResults.replaceChildren();
  if (!q) return;
  try {{
    const res = await fetch('/api/search?q=' + encodeURIComponent(q), {{headers:{{'X-Luma-Token': TOKEN}}}});
    if (!res.ok) return;
    const data = await res.json();
    const hits = [].concat(data.vault_notes || [], data.memories || [], data.tasks || []).slice(0, 10);
    if (!hits.length) {{ cmdResults.appendChild(mk('div', 'empty', 'No matches.')); return; }}
    hits.forEach(h => {{
      const row = mk('div', 'cmd-item', `${{h.title || h.slug || 'item'}}`);
      row.onclick = () => {{
        closeCmd();
        if (h.rel_path && typeof openVaultNote === 'function') openVaultNote(h.rel_path);
      }};
      cmdResults.appendChild(row);
    }});
  }} catch (_e) {{}}
}});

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
<div class="cmd-backdrop" id="cmd-palette" hidden>
  <div class="cmd-box" role="dialog" aria-modal="true" aria-label="Quick Search">
    <div style="display:flex;gap:8px;align-items:center">
      <input class="grow" id="cmd-input" placeholder="Quick search memories, tasks, notes, vault (Esc to close)...">
      <button class="btn ghost sm" id="cmd-close" type="button">Esc</button>
    </div>
    <div class="cmd-results" id="cmd-results"></div>
  </div>
</div>
</body>
</html>
"""

