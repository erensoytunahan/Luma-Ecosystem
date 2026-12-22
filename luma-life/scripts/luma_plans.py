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
    lang = str(profile.get("language", "tr")).strip().lower()
    domain = str(profile.get("domain", "general")).strip().lower()
    level = str(profile.get("skill_level", "beginner")).strip().lower()
    chosen_kind = normalize_kind(kind) if kind else recommended_kind(profile)
    is_en = lang == "en"

    if chosen_kind == "gdd":
        return {
            "kind": chosen_kind,
            "scope_in": "Core loop, controls, vertical slice, key risks." if is_en else "Temel oyun döngüsü, kontroller, dikey kesit ve temel riskler.",
            "scope_out": "Multiplayer, full campaign, final store marketing." if is_en else "Çok oyunculu mod, tüm senaryo, mağaza pazarlaması.",
            "acceptance_criteria": "Playable core loop with zero blocker bugs." if is_en else "Blocker hatası olmadan oynanabilir temel döngü.",
            "custom_sections": {
                ("Player Fantasy" if is_en else "Oyuncu Hissi"): "" if is_en else "",
                ("Asset Style" if is_en else "Görsel / Ses Tarzı"): "",
            },
            "milestones": [
                ("M1", "Core loop prototype" if is_en else "Temel döngü prototipi", "Playable test scene" if is_en else "Oynanabilir test sahnesi"),
                ("M2", "Vertical slice" if is_en else "Dikey kesit (Vertical Slice)", "Art/audio pass + 1 complete level" if is_en else "Görsel/ses uyumu + 1 tam bölüm"),
                ("M3", "Playtest & polish" if is_en else "Playtest & cila", "Fix blocker bugs and tune game feel" if is_en else "Blocker düzeltme ve hissiyat ayarı"),
            ],
        }

    if chosen_kind == "research_plan":
        return {
            "kind": chosen_kind,
            "scope_in": "Hypothesis, protocol design, controls, verification." if is_en else "Hipotez, protokol tasarımı, kontroller ve doğrulama.",
            "scope_out": "Unverified claims or unsupported conclusions." if is_en else "Doğrulanmamış iddialar ve kanıtsız sonuçlar.",
            "acceptance_criteria": "All citations/DOIs checked and limitations documented." if is_en else "Tüm kaynak/DOI kontrolleri ve sınırlılıklar belgelenmiş.",
            "custom_sections": {
                ("Controls & Variables" if is_en else "Kontroller ve Değişkenler"): "",
                ("Key Sources / DOI" if is_en else "Ana Kaynaklar / DOI"): "",
            },
            "milestones": [
                ("M1", "Literature & hypothesis" if is_en else "Literatür ve hipotez", "Sourced review table" if is_en else "Kaynaklı literatür özeti"),
                ("M2", "Protocol & data collection" if is_en else "Protokol ve veri toplama", "Clean verified dataset" if is_en else "Temiz ve doğrulanmış veri"),
                ("M3", "Analysis & write-up" if is_en else "Analiz ve raporlama", "Findings + limitations summary" if is_en else "Bulgu ve sınırlılık özeti"),
            ],
        }

    if chosen_kind == "story_brief":
        return {
            "kind": chosen_kind,
            "scope_in": "Core angle, primary sources, fact-check matrix, neutral draft." if is_en else "Ana açı, birincil kaynaklar, doğrulama matrisi ve tarafsız taslak.",
            "scope_out": "Speculation or single-source unconfirmed allegations." if is_en else "Spekülasyon veya tek kaynaklı doğrulanmamış iddialar.",
            "acceptance_criteria": "Every factual claim backed by at least one checked source." if is_en else "Her somut iddia en az bir kontrol edilmiş kaynakla destekli.",
            "custom_sections": {
                ("Key Quotes" if is_en else "Öne Çıkan Alıntılar"): "",
                ("Fact-Check Status" if is_en else "Teyit Durumu"): "",
            },
            "milestones": [
                ("M1", "Source outreach & notes" if is_en else "Kaynak görüşmeleri ve notlar", "Structured interview summary" if is_en else "Düzenli röportaj notları"),
                ("M2", "Fact-check matrix" if is_en else "Doğrulama (fact-check) matrisi", "Confirmed vs. open claims" if is_en else "Teyitli ve açık iddialar listesi"),
                ("M3", "Final draft & headline" if is_en else "Son taslak ve başlık", "Publish-ready neutral copy" if is_en else "Yayına hazır tarafsız metin"),
            ],
        }

    if chosen_kind == "roadmap":
        return {
            "kind": chosen_kind,
            "scope_in": "Topics, weak spots, practice sessions, checkpoints." if is_en else "Konu başlıkları, eksik noktalar, pratik ve kontrol noktaları.",
            "scope_out": "Passive rereading without self-testing." if is_en else "Kendini sınamadan pasif tekrar.",
            "acceptance_criteria": "Pass active-recall review on every core topic." if is_en else "Her ana konuda aktif tekrar sorularını başarıyla geçmek.",
            "custom_sections": {
                ("Resources" if is_en else "Kaynaklar"): "",
            },
            "milestones": [
                ("M1", "Core concepts" if is_en else "Temel kavramlar", "Plain-language summary notes" if is_en else "Sade özet notlar"),
                ("M2", "Practice & active recall" if is_en else "Pratik ve aktif tekrar", "Completed quiz / exercise set" if is_en else "Tamamlanmış soru / alıştırma seti"),
                ("M3", "Final review" if is_en else "Son tekrar", "Weak spots resolved" if is_en else "Eksik noktaların kapatılması"),
            ],
        }

    if chosen_kind == "goal_plan":
        return {
            "kind": chosen_kind,
            "scope_in": f"Simple, practical steps to finish: {title}" if is_en else f"Tamamlamak için sade ve pratik adımlar: {title}",
            "scope_out": "Unnecessary complexity or perfectionism in step 1." if is_en else "İlk adımda gereksiz karmaşıklık ve mükemmeliyetçilik.",
            "acceptance_criteria": "Clear outcome ready to use or share." if is_en else "Kullanıma veya paylaşıma hazır net bir sonuç.",
            "custom_sections": {
                ("Success Sign" if is_en else "Başarı Göstergesi"): "",
            },
            "milestones": [
                ("M1", "Clarify the goal" if is_en else "Hedefi netleştir", "1-paragraph simple plan" if is_en else "1 paragraflık sade plan"),
                ("M2", "First working draft" if is_en else "İlk çalışan taslak", "Usable v1 output" if is_en else "Kullanılabilir ilk çıktı"),
                ("M3", "Check & finish" if is_en else "Kontrol et ve bitir", "Verified final result" if is_en else "Doğrulanmış son çıktı"),
            ],
        }

    # Default PRD (software / pro / custom)
    return {
        "kind": chosen_kind,
        "scope_in": f"Core v1 scope for {title} ({domain}, {level})." if is_en else f"{title} için sade v1 kapsamı ({domain}, {level}).",
        "scope_out": "Non-essential extras deferred to v2." if is_en else "v2'ye bırakılan ikincil özellikler.",
        "acceptance_criteria": "All critical flows work and pass automated checks." if is_en else "Kritik akışların tamamı çalışır ve testlerden geçer.",
        "custom_sections": {
            ("Risks & Constraints" if is_en else "Riskler ve Kısıtlar"): "",
        },
        "milestones": [
            ("M1", "Spec & skeleton" if is_en else "Kapsam ve iskelet", "Approved 1-page plan + minimal structure" if is_en else "1 sayfalık plan + sade iskelet"),
            ("M2", "Core implementation" if is_en else "Çekirdek geliştirme", "Working end-to-end happy path" if is_en else "Çalışan uçtan uca ana akış"),
            ("M3", "Verification & ship" if is_en else "Doğrulama ve teslim", "Tests green + static scan clean" if is_en else "Testler yeşil + statik tarama temiz"),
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
                str(prof.get("language", "tr")),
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
