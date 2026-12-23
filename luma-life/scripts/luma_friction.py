#!/usr/bin/env python3
"""Luma Friction & Personalized Weekly Auto-R&D.

Zero external dependencies (Python 3.9+ stdlib only).
Tracks real recurring friction across independent sessions, feeds them into a
personalized weekly R&D dossier inside `<LUMA_LIFE_HOME>/vault/weekly/`, and
optionally auto-applies gate-verified upgrades strictly into isolated
`<LUMA_LIFE_HOME>/custom-*` directories (never modifying the shared Git core).
"""

from __future__ import annotations

import datetime as dt
import sys
import tempfile
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
_BUILD_SCRIPTS = _SCRIPT_DIR.parent.parent / "luma-build" / "scripts"
for _p in (str(_SCRIPT_DIR), str(_BUILD_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import luma_evolve  # noqa: E402
import luma_gate  # noqa: E402
import luma_memory  # noqa: E402
import luma_plans  # noqa: E402
import luma_profile  # noqa: E402
import luma_vault  # noqa: E402


def _now_iso() -> str:
    return luma_memory.now_iso()


def log_friction(
    *,
    project: str = "",
    fingerprint: str,
    session_id: str,
    tool: str = "luma",
    summary: str = "",
    minutes_lost: int = 0,
    occurred_at: str | None = None,
) -> dict[str, Any]:
    """Record a friction event idempotently per (project, fingerprint, session_id).

    Only a genuinely NEW event (`inserted=True`) occurring after `applied_at` can
    reopen a resolved or verified improvement.
    """
    proj = (project or "").strip()
    fp = (fingerprint or "").strip().lower()
    sid = (session_id or "").strip()
    if not fp or not sid:
        raise ValueError("fingerprint and session_id are required.")
    ts = (occurred_at or _now_iso()).strip()
    mins = max(0, int(minutes_lost))

    conn = luma_memory.get_conn()
    try:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO friction_events
                (project, tool, fingerprint, summary, session_id, occurred_at, minutes_lost)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (proj, (tool or "luma").strip(), fp, summary.strip(), sid, ts, mins),
        )
        inserted = cur.rowcount > 0

        reopened = False
        imp = conn.execute(
            "SELECT id, status, applied_at FROM friction_improvements WHERE project = ? AND fingerprint = ?",
            (proj, fp),
        ).fetchone()
        if (
            inserted
            and imp
            and imp["status"] in ("resolved", "verified")
            and imp["applied_at"]
            and ts > imp["applied_at"]
        ):
            conn.execute(
                "UPDATE friction_improvements SET status = 'reopened' WHERE id = ?",
                (imp["id"],),
            )
            reopened = True

        cnt_row = conn.execute(
            "SELECT COUNT(DISTINCT session_id) FROM friction_events WHERE project = ? AND fingerprint = ?",
            (proj, fp),
        ).fetchone()
        session_count = int(cnt_row[0]) if cnt_row else 0
        conn.commit()
        return {
            "ok": True,
            "inserted": inserted,
            "reopened": reopened,
            "project": proj,
            "fingerprint": fp,
            "session_id": sid,
            "session_count": session_count,
            "occurred_at": ts,
        }
    finally:
        conn.close()


def list_events(*, project: str = "", limit: int = 30) -> list[dict[str, Any]]:
    proj = project.strip()
    conn = luma_memory.get_conn()
    try:
        if proj:
            rows = conn.execute(
                "SELECT * FROM friction_events WHERE lower(project) = lower(?) ORDER BY occurred_at DESC, id DESC LIMIT ?",
                (proj, max(1, min(int(limit), 200))),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM friction_events ORDER BY occurred_at DESC, id DESC LIMIT ?",
                (max(1, min(int(limit), 200)),),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def list_candidates(*, min_sessions: int = 2, project: str = "") -> list[dict[str, Any]]:
    proj = project.strip()
    conn = luma_memory.get_conn()
    try:
        params: list[Any] = []
        where_sql = ""
        if proj:
            where_sql = "WHERE lower(e.project) = lower(?)"
            params.append(proj)
        params.append(max(1, int(min_sessions)))
        rows = conn.execute(
            f"""
            SELECT
                e.project,
                e.fingerprint,
                MAX(e.tool) AS tool,
                MAX(e.summary) AS summary,
                COUNT(DISTINCT e.session_id) AS session_count,
                SUM(e.minutes_lost) AS total_minutes_lost,
                MAX(e.occurred_at) AS last_seen,
                COALESCE(i.status, 'candidate') AS status,
                COALESCE(i.decision, '') AS decision,
                COALESCE(i.applied_at, '') AS applied_at,
                COALESCE(i.review_at, '') AS review_at
            FROM friction_events e
            LEFT JOIN friction_improvements i
                ON i.project = e.project AND i.fingerprint = e.fingerprint
            {where_sql}
            GROUP BY e.project, e.fingerprint
            HAVING COUNT(DISTINCT e.session_id) >= ?
               AND COALESCE(i.status, 'candidate') NOT IN ('resolved', 'verified')
            ORDER BY session_count DESC, total_minutes_lost DESC, last_seen DESC
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def resolve_friction(
    *,
    project: str = "",
    fingerprint: str,
    decision: str,
    review_days: int = 14,
    applied_at: str | None = None,
) -> dict[str, Any]:
    proj = project.strip()
    fp = fingerprint.strip().lower()
    dec = decision.strip()
    if not fp or not dec:
        raise ValueError("fingerprint and decision are required.")
    now_dt = dt.datetime.fromisoformat(applied_at) if applied_at else dt.datetime.now()
    applied_iso = now_dt.isoformat(timespec="seconds")
    review_iso = (now_dt + dt.timedelta(days=max(1, int(review_days)))).isoformat(timespec="seconds")

    conn = luma_memory.get_conn()
    try:
        conn.execute(
            """
            INSERT INTO friction_improvements (project, fingerprint, status, decision, applied_at, review_at)
            VALUES (?, ?, 'resolved', ?, ?, ?)
            ON CONFLICT(project, fingerprint) DO UPDATE SET
                status = 'resolved',
                decision = excluded.decision,
                applied_at = excluded.applied_at,
                review_at = excluded.review_at
            """,
            (proj, fp, dec, applied_iso, review_iso),
        )
        conn.commit()
        return {
            "ok": True,
            "project": proj,
            "fingerprint": fp,
            "status": "resolved",
            "decision": dec,
            "applied_at": applied_iso,
            "review_at": review_iso,
        }
    finally:
        conn.close()


def verify_improvements(*, now_iso: str | None = None) -> dict[str, Any]:
    check_ts = (now_iso or _now_iso()).strip()
    conn = luma_memory.get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM friction_improvements WHERE status = 'resolved' AND review_at != '' AND review_at <= ?",
            (check_ts,),
        ).fetchall()
        verified: list[dict[str, str]] = []
        reopened: list[dict[str, str]] = []
        for r in rows:
            recurred = conn.execute(
                """
                SELECT COUNT(*) FROM friction_events
                WHERE project = ? AND fingerprint = ? AND occurred_at > ?
                """,
                (r["project"], r["fingerprint"], r["applied_at"]),
            ).fetchone()[0]
            if int(recurred) > 0:
                conn.execute("UPDATE friction_improvements SET status = 'reopened' WHERE id = ?", (r["id"],))
                reopened.append({"project": r["project"], "fingerprint": r["fingerprint"]})
            else:
                conn.execute("UPDATE friction_improvements SET status = 'verified' WHERE id = ?", (r["id"],))
                verified.append({"project": r["project"], "fingerprint": r["fingerprint"]})
        conn.commit()
        return {
            "ok": True,
            "checked": len(rows),
            "verified": verified,
            "reopened": reopened,
        }
    finally:
        conn.close()


def _proposal_passes_gate(proposal: dict[str, Any]) -> bool:
    """Validate proposal text in an isolated temp directory via luma-gate."""
    body = str(proposal.get("body") or "")
    title = str(proposal.get("title") or "")
    with tempfile.TemporaryDirectory(prefix="luma_rd_gate_") as tmp:
        stage = Path(tmp) / "item.md"
        stage.write_text(f"# {title}\n\n{body}\n", encoding="utf-8")
        scan = luma_gate.scan_repo(Path(tmp))
    return bool(scan.get("passed")) and int(scan.get("score", 0)) >= 90


def weekly_rd(
    *,
    project: str = "",
    auto_apply_safe: bool = False,
) -> dict[str, Any]:
    """Run personalized weekly R&D based on profile + real friction + 7-day activity.

    Writes an Obsidian-compatible weekly summary note to `<LUMA_LIFE_HOME>/vault/weekly/YYYY-Www.md`.
    When `auto_apply_safe=True`, snapshots state first and applies ONLY gate-verified
    proposals into isolated `<LUMA_LIFE_HOME>/custom-*` directories.
    """
    proj = project.strip()
    profile = luma_profile.load_profile()
    domain = str(profile.get("domain") or "general")
    lang = str(profile.get("language") or "tr").strip().lower()
    is_en = lang == "en"

    now_dt = dt.datetime.now()
    iso_year, iso_week, _ = now_dt.isocalendar()
    week_id = f"{iso_year}-W{iso_week:02d}"
    cutoff = (now_dt - dt.timedelta(days=7)).isoformat(timespec="seconds")
    today = now_dt.date().isoformat()

    conn = luma_memory.get_conn()
    try:
        if proj:
            done_7d = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE project = ? AND done = 1 AND completed_at >= ?",
                    (proj, cutoff),
                ).fetchone()[0]
            )
            open_cnt = int(
                conn.execute("SELECT COUNT(*) FROM tasks WHERE project = ? AND done = 0", (proj,)).fetchone()[0]
            )
            overdue_cnt = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE project = ? AND done = 0 AND due_date != '' AND due_date < ?",
                    (proj, today),
                ).fetchone()[0]
            )
            handoff_rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, title, created_at FROM handoffs WHERE project = ? AND created_at >= ? ORDER BY id DESC LIMIT 5",
                    (proj, cutoff),
                ).fetchall()
            ]
        else:
            done_7d = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 1 AND completed_at >= ?",
                    (cutoff,),
                ).fetchone()[0]
            )
            open_cnt = int(conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 0").fetchone()[0])
            overdue_cnt = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 0 AND due_date != '' AND due_date < ?",
                    (today,),
                ).fetchone()[0]
            )
            handoff_rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, title, created_at FROM handoffs WHERE created_at >= ? ORDER BY id DESC LIMIT 5",
                    (cutoff,),
                ).fetchall()
            ]
    finally:
        conn.close()

    active_plans = luma_plans.list_plans(project=proj, status="active", limit=5)
    candidates = list_candidates(min_sessions=2, project=proj)

    # Generate personalized upgrade proposals (deterministic & idempotent)
    proposals_created: list[dict[str, Any]] = []
    try:
        analyzed = luma_evolve.analyze_and_propose(profile, luma_memory.db_path())
        items = analyzed if isinstance(analyzed, list) else (analyzed.get("created") or [])
        for item in items:
            proposals_created.append(item)
    except Exception:
        pass

    for c in candidates[:5]:
        fp = str(c["fingerprint"])
        c_proj = str(c["project"] or "general")
        title = (
            f"Prevent repeated friction: {fp}"
            if is_en
            else f"Tekrarlanan sürtünmeyi önle: {fp}"
        )
        summary = (
            f"Seen across {c['session_count']} sessions ({c['total_minutes_lost']} min lost) in {c_proj}."
            if is_en
            else f"{c_proj} içinde {c['session_count']} farklı oturumda ({c['total_minutes_lost']} dk kayıp) görüldü."
        )
        body = (
            f"# {title}\n\n"
            f"- **Project:** {c_proj}\n"
            f"- **Fingerprint:** `{fp}`\n"
            f"- **Sessions:** {c['session_count']}\n"
            f"- **Checklist:**\n"
            f"  1. Reproduce and isolate root cause before retrying.\n"
            f"  2. Add a deterministic check or pre-flight note for `{fp}`.\n"
            f"  3. Close the loop with `luma-life friction resolve` once fixed.\n"
        )
        prop = luma_evolve.propose_upgrade(
            title=title,
            domain=domain,
            kind="rule",
            summary=summary,
            body=body,
            rationale=f"Auto-generated from {c['session_count']} distinct friction sessions.",
            slug=luma_evolve.slugify(f"fix-{fp}"),
            deterministic_id=True,
        )
        if prop.get("status") == "pending":
            proposals_created.append(prop)

    auto_applied: list[str] = []
    auto_skipped: list[str] = []
    snapshot_path = ""
    if auto_apply_safe is True:
        scoped_ids = {str(p.get("id") or "") for p in proposals_created if p.get("id")}
        pending = [p for p in luma_evolve.list_inbox(status="pending") if str(p.get("id") or "") in scoped_ids]
        if pending:
            snap = luma_evolve.create_snapshot("pre-weekly-rd")
            snapshot_path = str(snap.get("path") or snap.get("snapshot_path") or "")
            for prop in pending:
                pid = str(prop.get("id") or "")
                if not pid:
                    continue
                if _proposal_passes_gate(prop):
                    try:
                        luma_evolve.apply_proposal(pid)
                        auto_applied.append(pid)
                    except Exception:
                        auto_skipped.append(pid)
                else:
                    auto_skipped.append(pid)

    # Compose Obsidian-compatible weekly dossier in vault/weekly/<YYYY-Www>.md
    if is_en:
        coach = (
            f"Completed {done_7d} task(s), {open_cnt} open ({overdue_cnt} overdue), "
            f"{len(active_plans)} active plan(s), {len(candidates)} friction candidate(s), "
            f"{len(auto_applied)} auto-applied upgrade(s)."
        )
        md_lines = [
            f"# Weekly R&D & Pulse — {week_id}",
            "",
            f"- **Domain:** `{domain}` | **Scope:** `{proj or 'all'}`",
            f"- **Summary:** {coach}",
            "",
            "## Metrics (Last 7 Days)",
            f"- Completed tasks: **{done_7d}**",
            f"- Open tasks: **{open_cnt}** (overdue: **{overdue_cnt}**)",
            f"- Session handoffs: **{len(handoff_rows)}**",
            f"- Recurring friction candidates (2+ sessions): **{len(candidates)}**",
            "",
            "## Active Plans",
        ]
    else:
        coach = (
            f"Son 7 günde {done_7d} görev tamamlandı, {open_cnt} açık ({overdue_cnt} gecikmiş), "
            f"{len(active_plans)} aktif plan, {len(candidates)} sürtünme adayı, "
            f"{len(auto_applied)} güvenli otomatik yükseltme uygulandı."
        )
        md_lines = [
            f"# Haftalık Ar-Ge & Nabız — {week_id}",
            "",
            f"- **Alan (Domain):** `{domain}` | **Kapsam:** `{proj or 'tümü'}`",
            f"- **Özet:** {coach}",
            "",
            "## Metrikler (Son 7 Gün)",
            f"- Tamamlanan görev: **{done_7d}**",
            f"- Açık görev: **{open_cnt}** (gecikmiş: **{overdue_cnt}**)",
            f"- Oturum devri: **{len(handoff_rows)}**",
            f"- Tekrarlayan sürtünme adayı (2+ oturum): **{len(candidates)}**",
            "",
            "## Aktif Planlar",
        ]

    if active_plans:
        for p in active_plans:
            prog = p.get("progress") or {"done": 0, "total": 0}
            md_lines.append(f"- [[{p['title']}]] ({prog['done']}/{prog['total']})")
    else:
        md_lines.append("- —")

    md_lines.extend(["", "## Friction Candidates" if is_en else "## Sürtünme Adayları"])
    if candidates:
        for c in candidates:
            md_lines.append(
                f"- `{c['project'] or 'global'}` / `{c['fingerprint']}` — "
                f"{c['session_count']} sessions, {c['total_minutes_lost']} min"
            )
    else:
        md_lines.append("- —")

    md_lines.extend(["", "## Recent Handoffs" if is_en else "## Son Devir Notları"])
    if handoff_rows:
        for h in handoff_rows:
            md_lines.append(f"- [[{h['title']}]] ({str(h['created_at'])[:10]})")
    else:
        md_lines.append("- —")

    note = luma_vault.upsert_vault_note(
        title=f"Weekly R&D {week_id}" if is_en else f"Haftalık Ar-Ge {week_id}",
        body="\n".join(md_lines) + "\n",
        folder="weekly",
        tags=["weekly", "rd", luma_vault.slugify(domain)],
        project=proj,
        slug=f"{week_id.lower()}-{luma_vault.slugify(proj)}" if proj else week_id.lower(),
    )

    return {
        "ok": True,
        "week": week_id,
        "language": lang,
        "domain": domain,
        "project": proj,
        "metrics": {
            "completed_tasks_7d": done_7d,
            "open_tasks": open_cnt,
            "overdue_tasks": overdue_cnt,
            "active_plans": len(active_plans),
            "handoffs_7d": len(handoff_rows),
            "friction_candidates": len(candidates),
        },
        "friction_candidates": candidates,
        "proposals_created_count": len(proposals_created),
        "auto_applied": auto_applied,
        "auto_skipped": auto_skipped,
        "snapshot_path": snapshot_path,
        "vault_note": note,
        "vault_rel_path": str(note.get("rel_path") or f"weekly/{week_id.lower()}.md"),
        "coach_summary": coach,
    }
