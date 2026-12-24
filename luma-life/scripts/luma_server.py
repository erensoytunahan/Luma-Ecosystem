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

import luma_editorial  # noqa: E402
import luma_evolve  # noqa: E402
import luma_friction  # noqa: E402
import luma_gate  # noqa: E402
import luma_life  # noqa: E402
import luma_memory  # noqa: E402
import luma_plans  # noqa: E402
import luma_profile  # noqa: E402
import luma_pack  # noqa: E402
import luma_ui  # noqa: E402
import luma_vault  # noqa: E402
import luma_voice  # noqa: E402

render_app_html = luma_ui.render_app_html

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
    if not luma_profile.profile_exists():
        profile["language"] = luma_profile.detect_system_language()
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
        "friction_candidates": luma_friction.list_candidates(min_sessions=2, project=proj),
    }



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
                if path == "/api/friction/candidates":
                    proj = (qs.get("project") or [""])[0]
                    self._send_json({"ok": True, "candidates": luma_friction.list_candidates(min_sessions=2, project=proj)})
                    return
                if path == "/api/voice/card":
                    style = (qs.get("style") or ["default"])[0]
                    try:
                        card = luma_voice.build_voice_card(style)
                        self._send_json({"ok": True, "styles": luma_voice.list_styles(), **card})
                    except ValueError as exc:
                        self._send_json({"error": str(exc)}, 400)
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
                        (title, str(body.get("body", "")), str(body.get("tag", "general")) or "general", luma_life.now_iso(), proj),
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
                    if luma_profile.profile_exists():
                        raise ValueError("Profile already exists. Open Settings to edit it.")
                    lang = str(body.get("language", "en"))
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
                        starter_title = "Starter Plan"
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
                        language=str(body.get("language", "en")),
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

                if path == "/api/editorial/check":
                    if "text" not in body or not isinstance(body.get("text"), str):
                        raise ValueError("Provide inline 'text' string.")
                    res = luma_editorial.analyze_text(
                        body["text"],
                        mode=str(body.get("mode") or "general"),
                        lang=str(body.get("lang") or "auto"),
                        voice_style=str(body.get("voice_style") or ""),
                    )
                    self._send_json(res)
                    return

                if path == "/api/voice/learn":
                    if "text" not in body or not isinstance(body.get("text"), str):
                        raise ValueError("Provide inline 'text' string.")
                    res = luma_voice.learn_from_texts(
                        [body["text"]],
                        style=str(body.get("style") or "default"),
                        lang=str(body.get("lang") or "auto"),
                    )
                    self._send_json(res)
                    return

                if path == "/api/pulse/weekly":
                    res = luma_friction.weekly_rd(
                        project=str(body.get("project", "")),
                        auto_apply_safe=body.get("auto_apply_safe") is True,
                    )
                    self._send_json(res)
                    return

                if path == "/api/friction/log":
                    res = luma_friction.log_friction(
                        project=str(body.get("project", "")),
                        fingerprint=str(body["fingerprint"]),
                        session_id=str(body["session_id"]),
                        tool=str(body.get("tool", "luma")),
                        summary=str(body.get("summary", "")),
                        minutes_lost=int(body.get("minutes_lost", 0)),
                    )
                    self._send_json(res)
                    return

                if path == "/api/pack/export":
                    res = luma_pack.export_pack(
                        str(body["name"]),
                        description=str(body.get("description", "")),
                    )
                    self._send_json(res, 200 if res.get("ok") else 400)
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
