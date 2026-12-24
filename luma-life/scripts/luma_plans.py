#!/usr/bin/env python3
"""Luma Plans — Adaptive personal PRDs, GDDs, research plans, roadmaps, and milestones.

Zero external dependencies (Python 3.9+ stdlib only).
Adapts automatically to the user's local profile (domain, skill_level, language) while
allowing arbitrary custom plan kinds and custom sections.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import luma_memory  # noqa: E402
import luma_profile  # noqa: E402

DEFAULT_KINDS = ("prd", "gdd", "research_plan", "story_brief", "goal_plan", "roadmap", "checklist")
VALID_PLAN_STATUSES = ("draft", "active", "completed", "archived")
VALID_MILESTONE_STATUSES = ("pending", "in_progress", "done")
KIND_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")


def normalize_kind(raw: str) -> str:
    cleaned = raw.strip().lower().replace(" ", "-")
    if not cleaned:
        return ""
    if not KIND_RE.match(cleaned):
        raise ValueError(f"Invalid plan kind '{raw}'. Use 2-32 lowercase chars (a-z, 0-9, -, _).")
    return cleaned


def recommended_kind(profile: dict[str, Any]) -> str:
    domain = str(profile.get("domain", "general")).strip().lower()
    level = str(profile.get("skill_level", "beginner")).strip().lower()
    if "game" in domain or "oyun" in domain:
        return "gdd"
    if "bio" in domain or "biyo" in domain or "research" in domain or "arastir" in domain:
        return "research_plan"
    if "journal" in domain or "gazet" in domain or "media" in domain or "medya" in domain:
        return "story_brief"
    if "student" in domain or "ogren" in domain or "öğren" in domain:
        return "roadmap"
    if "software" in domain or "dev" in domain or "code" in domain or "yazilim" in domain:
        return "prd"
    if level == "beginner":
        return "goal_plan"
    return "prd"


def adaptive_blueprint(profile: dict[str, Any], title: str, kind: str = "") -> dict[str, Any]:
    domain = str(profile.get("domain", "general")).strip().lower()
    level = str(profile.get("skill_level", "beginner")).strip().lower()
    chosen_kind = normalize_kind(kind) if kind else recommended_kind(profile)

    if chosen_kind == "gdd":
        return {
            "kind": chosen_kind,
            "scope_in": "Core loop, controls, vertical slice, key risks.",
            "scope_out": "Multiplayer, full campaign, final store marketing.",
            "acceptance_criteria": "Playable core loop with zero blocker bugs.",
            "custom_sections": {
                ("Player Fantasy"): "",
                ("Asset Style"): "",
            },
            "milestones": [
                ("M1", "Core loop prototype", "Playable test scene"),
                ("M2", "Vertical slice", "Art/audio pass + 1 complete level"),
                ("M3", "Playtest & polish", "Fix blocker bugs and tune game feel"),
            ],
        }

    if chosen_kind == "research_plan":
        return {
            "kind": chosen_kind,
            "scope_in": "Hypothesis, protocol design, controls, verification.",
            "scope_out": "Unverified claims or unsupported conclusions.",
            "acceptance_criteria": "All citations/DOIs checked and limitations documented.",
            "custom_sections": {
                ("Controls & Variables"): "",
                ("Key Sources / DOI"): "",
            },
            "milestones": [
                ("M1", "Literature & hypothesis", "Sourced review table"),
                ("M2", "Protocol & data collection", "Clean verified dataset"),
                ("M3", "Analysis & write-up", "Findings + limitations summary"),
            ],
        }

    if chosen_kind == "story_brief":
        return {
            "kind": chosen_kind,
            "scope_in": "Core angle, primary sources, fact-check matrix, neutral draft.",
            "scope_out": "Speculation or single-source unconfirmed allegations.",
            "acceptance_criteria": "Every factual claim backed by at least one checked source.",
            "custom_sections": {
                ("Key Quotes"): "",
                ("Fact-Check Status"): "",
            },
            "milestones": [
                ("M1", "Source outreach & notes", "Structured interview summary"),
                ("M2", "Fact-check matrix", "Confirmed vs. open claims"),
                ("M3", "Final draft & headline", "Publish-ready neutral copy"),
            ],
        }

    if chosen_kind == "roadmap":
        return {
            "kind": chosen_kind,
            "scope_in": "Topics, weak spots, practice sessions, checkpoints.",
            "scope_out": "Passive rereading without self-testing.",
            "acceptance_criteria": "Pass active-recall review on every core topic.",
            "custom_sections": {
                ("Resources"): "",
            },
            "milestones": [
                ("M1", "Core concepts", "Plain-language summary notes"),
                ("M2", "Practice & active recall", "Completed quiz / exercise set"),
                ("M3", "Final review", "Weak spots resolved"),
            ],
        }

    if chosen_kind == "goal_plan":
        return {
            "kind": chosen_kind,
            "scope_in": f"Simple, practical steps to finish: {title}",
            "scope_out": "Unnecessary complexity or perfectionism in step 1.",
            "acceptance_criteria": "Clear outcome ready to use or share.",
            "custom_sections": {
                ("Success Sign"): "",
            },
            "milestones": [
                ("M1", "Clarify the goal", "1-paragraph simple plan"),
                ("M2", "First working draft", "Usable v1 output"),
                ("M3", "Check & finish", "Verified final result"),
            ],
        }

    # Default PRD (software / pro / custom)
    return {
        "kind": chosen_kind,
        "scope_in": f"Core v1 scope for {title} ({domain}, {level}).",
        "scope_out": "Non-essential extras deferred to v2.",
        "acceptance_criteria": "All critical flows work and pass automated checks.",
        "custom_sections": {
            ("Risks & Constraints"): "",
        },
        "milestones": [
            ("M1", "Spec & skeleton", "Approved 1-page plan + minimal structure"),
            ("M2", "Core implementation", "Working end-to-end happy path"),
            ("M3", "Verification & ship", "Tests green + static scan clean"),
        ],
    }


def _row_to_plan(row: Any, milestones: list[dict[str, Any]]) -> dict[str, Any]:
    try:
        sections = json.loads(str(row["custom_sections_json"] or "{}"))
        if not isinstance(sections, dict):
            sections = {}
    except ValueError:
        sections = {}
    done_cnt = sum(1 for m in milestones if m["status"] == "done")
    return {
        "id": int(row["id"]),
        "project": str(row["project"]),
        "kind": str(row["kind"]),
        "title": str(row["title"]),
        "domain": str(row["domain"]),
        "skill_level": str(row["skill_level"]),
        "language": str(row["language"]),
        "summary": str(row["summary"]),
        "scope_in": str(row["scope_in"]),
        "scope_out": str(row["scope_out"]),
        "acceptance_criteria": str(row["acceptance_criteria"]),
        "custom_sections": sections,
        "status": str(row["status"]),
        "progress": {"done": done_cnt, "total": len(milestones)},
        "milestones": milestones,
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
    }


def _fetch_milestones(conn: Any, plan_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, plan_id, project, code, title, deliverable, due_date, status, position, created_at, completed_at
        FROM milestones
        WHERE plan_id = ?
        ORDER BY position ASC, id ASC
        """,
        (int(plan_id),),
    ).fetchall()
    return [dict(r) for r in rows]


def create_plan(
    *,
    title: str,
    project: str = "",
    kind: str = "",
    summary: str = "",
    profile: dict[str, Any] | None = None,
    with_defaults: bool = True,
    scope_in: str = "",
    scope_out: str = "",
    acceptance_criteria: str = "",
    custom_sections: dict[str, str] | None = None,
) -> dict[str, Any]:
    title_clean = title.strip()
    if not title_clean:
        raise ValueError("Plan title cannot be empty.")
    prof = profile if profile is not None else luma_profile.load_profile()
    bp = adaptive_blueprint(prof, title_clean, kind=kind)
    proj = project.strip() or title_clean[:32]
    sections = dict(bp["custom_sections"]) if with_defaults else {}
    if custom_sections:
        for k, v in custom_sections.items():
            if str(k).strip():
                sections[str(k).strip()] = str(v)

    ts = luma_memory.now_iso()
    conn = luma_memory.get_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO plans (
                project, kind, title, domain, skill_level, language,
                summary, scope_in, scope_out, acceptance_criteria,
                custom_sections_json, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
            """,
            (
                proj,
                bp["kind"],
                title_clean,
                str(prof.get("domain", "general")),
                str(prof.get("skill_level", "beginner")),
                str(prof.get("language", "en")),
                summary.strip(),
                scope_in.strip() or (bp["scope_in"] if with_defaults else ""),
                scope_out.strip() or (bp["scope_out"] if with_defaults else ""),
                acceptance_criteria.strip() or (bp["acceptance_criteria"] if with_defaults else ""),
                json.dumps(sections, ensure_ascii=False),
                ts,
                ts,
            ),
        )
        plan_id = int(cur.lastrowid)
        if with_defaults:
            for idx, (code, m_title, deliverable) in enumerate(bp["milestones"], start=1):
                conn.execute(
                    """
                    INSERT INTO milestones (
                        plan_id, project, code, title, deliverable, due_date, status, position, created_at
                    ) VALUES (?, ?, ?, ?, ?, '', 'pending', ?, ?)
                    """,
                    (plan_id, proj, code, m_title, deliverable, idx, ts),
                )
        luma_memory._bump_revision(conn)
        conn.commit()
        row = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
        return _row_to_plan(row, _fetch_milestones(conn, plan_id))
    finally:
        conn.close()


def get_plan(plan_id: int) -> dict[str, Any]:
    conn = luma_memory.get_conn()
    try:
        row = conn.execute("SELECT * FROM plans WHERE id = ?", (int(plan_id),)).fetchone()
        if not row:
            raise ValueError(f"Plan #{plan_id} not found.")
        return _row_to_plan(row, _fetch_milestones(conn, int(plan_id)))
    finally:
        conn.close()


def list_plans(*, project: str = "", status: str = "", limit: int = 20) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if project.strip():
        clauses.append("project = ?")
        params.append(project.strip())
    if status.strip():
        st = status.strip().lower()
        if st not in VALID_PLAN_STATUSES:
            raise ValueError(f"Invalid plan status '{status}'.")
        clauses.append("status = ?")
        params.append(st)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    params.append(max(1, min(100, int(limit))))

    conn = luma_memory.get_conn()
    try:
        rows = conn.execute(
            f"SELECT * FROM plans {where} ORDER BY updated_at DESC, id DESC LIMIT ?",
            params,
        ).fetchall()
        return [_row_to_plan(r, _fetch_milestones(conn, int(r["id"]))) for r in rows]
    finally:
        conn.close()


def set_custom_section(plan_id: int, heading: str, content: str) -> dict[str, Any]:
    key = heading.strip()
    if not key:
        raise ValueError("Section heading cannot be empty.")
    conn = luma_memory.get_conn()
    try:
        row = conn.execute("SELECT * FROM plans WHERE id = ?", (int(plan_id),)).fetchone()
        if not row:
            raise ValueError(f"Plan #{plan_id} not found.")
        try:
            sections = json.loads(str(row["custom_sections_json"] or "{}"))
            if not isinstance(sections, dict):
                sections = {}
        except ValueError:
            sections = {}
        sections[key] = content.strip()
        conn.execute(
            "UPDATE plans SET custom_sections_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(sections, ensure_ascii=False), luma_memory.now_iso(), int(plan_id)),
        )
        luma_memory._bump_revision(conn)
        conn.commit()
        updated = conn.execute("SELECT * FROM plans WHERE id = ?", (int(plan_id),)).fetchone()
        return _row_to_plan(updated, _fetch_milestones(conn, int(plan_id)))
    finally:
        conn.close()


def add_milestone(
    plan_id: int,
    title: str,
    *,
    code: str = "",
    deliverable: str = "",
    due_date: str = "",
) -> dict[str, Any]:
    m_title = title.strip()
    if not m_title:
        raise ValueError("Milestone title cannot be empty.")
    conn = luma_memory.get_conn()
    try:
        plan_row = conn.execute("SELECT id, project FROM plans WHERE id = ?", (int(plan_id),)).fetchone()
        if not plan_row:
            raise ValueError(f"Plan #{plan_id} not found.")
        max_pos = int(
            conn.execute("SELECT COALESCE(MAX(position), 0) FROM milestones WHERE plan_id = ?", (int(plan_id),)).fetchone()[0]
        )
        pos = max_pos + 1
        m_code = code.strip() or f"M{pos}"
        ts = luma_memory.now_iso()
        cur = conn.execute(
            """
            INSERT INTO milestones (
                plan_id, project, code, title, deliverable, due_date, status, position, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (int(plan_id), str(plan_row["project"]), m_code, m_title, deliverable.strip(), due_date.strip(), pos, ts),
        )
        conn.execute("UPDATE plans SET updated_at = ? WHERE id = ?", (ts, int(plan_id)))
        luma_memory._bump_revision(conn)
        conn.commit()
        row = conn.execute("SELECT * FROM milestones WHERE id = ?", (int(cur.lastrowid),)).fetchone()
        return dict(row)
    finally:
        conn.close()


def set_milestone_status(milestone_id: int, status: str) -> dict[str, Any]:
    st = status.strip().lower()
    if st not in VALID_MILESTONE_STATUSES:
        raise ValueError(f"Invalid milestone status '{status}'. Choose one of: {', '.join(VALID_MILESTONE_STATUSES)}.")
    conn = luma_memory.get_conn()
    try:
        row = conn.execute("SELECT * FROM milestones WHERE id = ?", (int(milestone_id),)).fetchone()
        if not row:
            raise ValueError(f"Milestone #{milestone_id} not found.")
        ts = luma_memory.now_iso()
        completed_at = ts if st == "done" else ""
        conn.execute(
            "UPDATE milestones SET status = ?, completed_at = ? WHERE id = ?",
            (st, completed_at, int(milestone_id)),
        )
        conn.execute("UPDATE plans SET updated_at = ? WHERE id = ?", (ts, int(row["plan_id"])))
        luma_memory._bump_revision(conn)
        conn.commit()
        updated = conn.execute("SELECT * FROM milestones WHERE id = ?", (int(milestone_id),)).fetchone()
        return dict(updated)
    finally:
        conn.close()


def milestone_to_task(milestone_id: int) -> dict[str, Any]:
    conn = luma_memory.get_conn()
    try:
        ms = conn.execute("SELECT * FROM milestones WHERE id = ?", (int(milestone_id),)).fetchone()
        if not ms:
            raise ValueError(f"Milestone #{milestone_id} not found.")
        task_title = f"[{ms['code']}] {ms['title']}"
        cur = conn.execute(
            "INSERT INTO tasks (title, due_date, priority, created_at, project) VALUES (?, ?, 'normal', ?, ?)",
            (task_title, str(ms["due_date"]), luma_memory.now_iso(), str(ms["project"])),
        )
        luma_memory._bump_revision(conn)
        conn.commit()
        return {"ok": True, "task_id": int(cur.lastrowid), "title": task_title, "project": str(ms["project"])}
    finally:
        conn.close()


def render_plan_markdown(plan_id: int) -> str:
    plan = get_plan(plan_id)
    lines = [
        f"# {plan['title']} ({plan['kind'].upper()})",
        "",
        f"- **Project:** {plan['project'] or '—'}",
        f"- **Status:** {plan['status']}",
        f"- **Profile Context:** {plan['domain']} / {plan['skill_level']} / {plan['language']}",
        f"- **Progress:** {plan['progress']['done']}/{plan['progress']['total']} milestones",
        "",
    ]
    if plan["summary"]:
        lines.extend(["## Summary", plan["summary"], ""])
    if plan["scope_in"]:
        lines.extend(["## In Scope", plan["scope_in"], ""])
    if plan["scope_out"]:
        lines.extend(["## Out of Scope", plan["scope_out"], ""])
    if plan["acceptance_criteria"]:
        lines.extend(["## Acceptance Criteria", plan["acceptance_criteria"], ""])
    for heading, body in (plan.get("custom_sections") or {}).items():
        lines.extend([f"## {heading}", body or "_(empty)_", ""])
    lines.append("## Milestones")
    if not plan["milestones"]:
        lines.append("- _(none)_")
    else:
        for m in plan["milestones"]:
            mark = "x" if m["status"] == "done" else ("~" if m["status"] == "in_progress" else " ")
            due = f" (due: {m['due_date']})" if m["due_date"] else ""
            deliv = f" — {m['deliverable']}" if m["deliverable"] else ""
            lines.append(f"- [{mark}] **{m['code']}** {m['title']}{deliv}{due}")
    return "\n".join(lines) + "\n"
