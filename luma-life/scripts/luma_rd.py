#!/usr/bin/env python3
"""Luma R&D Bridge — Privacy-safe passive signal brief, gate-verified proposal
staging, and 14-day effectiveness/pruning review for personal evolution.

Pure Python 3.9+ stdlib. Never reads or exposes `expenses`, never auto-applies
AI-generated proposals, and keeps all personal data strictly local.
"""

from __future__ import annotations

import datetime as dt
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
_BUILD_SCRIPTS = _SCRIPT_DIR.parent.parent / "luma-build" / "scripts"
for _p in (str(_SCRIPT_DIR), str(_BUILD_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import luma_evolve  # noqa: E402
import luma_friction  # noqa: E402
import luma_gate  # noqa: E402
import luma_memory  # noqa: E402
import luma_profile  # noqa: E402

MAX_PROPOSAL_BYTES = 64_000

_EMAIL_RE = re.compile(r"[^\s@<>\"'(),;:/\\]{1,64}@[^\s@<>\"'(),;:/\\]{1,253}\.[^\s@<>\"'(),;:/\\.]{2,24}")
_HOME_PATH_RE = re.compile(r"(?:/Users/[^/\s\"']+|/home/[^/\s\"']+)")
_CRED_RE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{12,})\b")
_WORD_RE = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşü][A-Za-zÇĞİÖŞÜçğıöşü0-9_-]{2,}")

_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "into", "about", "your",
        "have", "has", "was", "were", "are", "not", "but", "you", "all", "new", "use",
        "add", "fix", "run", "set", "get", "update", "check", "test", "todo", "task",
        "note", "genel", "bir", "için", "icin", "olan", "olarak", "gibi", "daha",
        "ile", "veya", "ama", "çok", "cok", "her", "bu", "şu", "var", "yok", "yap",
        "ekle", "kontrol", "guncelle", "güncelle", "son", "ilk", "yeni", "plan",
    }
)


def _tr_lower(value: str) -> str:
    return value.replace("İ", "i").replace("I", "ı").lower()


def _redact_text(value: str) -> str:
    out = _EMAIL_RE.sub("[REDACTED_EMAIL]", value)
    out = _HOME_PATH_RE.sub("/Users/[REDACTED]", out)
    out = _CRED_RE.sub("[REDACTED_SECRET]", out)
    return out


def _contains_pii_or_secret(value: str) -> bool:
    return bool(
        _EMAIL_RE.search(value)
        or _HOME_PATH_RE.search(value)
        or _CRED_RE.search(value)
    )


def _installed_custom_slugs() -> dict[str, list[str]]:
    base = luma_evolve.state_dir()
    result: dict[str, list[str]] = {"skills": [], "templates": [], "rules": []}
    skill_dir = base / "custom-skills"
    if skill_dir.is_dir() and not skill_dir.is_symlink():
        result["skills"] = sorted(
            p.name for p in skill_dir.iterdir() if p.is_dir() and not p.is_symlink()
        )
    tpl_dir = base / "custom-templates"
    if tpl_dir.is_dir() and not tpl_dir.is_symlink():
        result["templates"] = sorted(
            p.stem for p in tpl_dir.glob("*.md") if p.is_file() and not p.is_symlink()
        )
    rule_dir = base / "custom-rules"
    if rule_dir.is_dir() and not rule_dir.is_symlink():
        result["rules"] = sorted(
            p.stem for p in rule_dir.glob("*.md") if p.is_file() and not p.is_symlink()
        )
    return result


def build_evolve_brief(*, days: int = 14, project: str = "") -> dict[str, Any]:
    """Build a privacy-safe R&D brief from recent passive local signals (excludes expenses)."""
    window_days = max(1, min(int(days), 90))
    proj = (project or "").strip()
    profile = luma_profile.load_profile()
    lang = str(profile.get("language") or "tr").strip().lower()
    domain = str(profile.get("domain") or "general").strip().lower()
    prefs = profile.get("learned_preferences")
    prefs_count = len(prefs) if isinstance(prefs, list) else 0

    profile_summary = {
        "language": lang,
        "skill_level": str(profile.get("skill_level") or "beginner"),
        "domain": domain,
        "tone": str(profile.get("tone") or "plain"),
        "budget_mode": str(profile.get("budget_mode") or "balanced"),
        "learned_preferences_count": prefs_count,
    }

    now_dt = dt.datetime.now()
    cutoff = (now_dt - dt.timedelta(days=window_days)).isoformat(timespec="seconds")
    today = now_dt.date().isoformat()
    week_ago = (now_dt.date() - dt.timedelta(days=7)).isoformat()

    topic_counter: Counter[str] = Counter()
    active_projects: list[dict[str, Any]] = []
    open_tasks = 0
    completed_window = 0
    overdue_tasks = 0
    anti_loop_count = 0
    handoff_blockers = 0
    stalled_milestones = 0
    failed_gates = 0

    conn = luma_memory.get_conn()
    try:
        # Strict privacy rule: never query `expenses` in R&D briefs.
        if proj:
            open_tasks = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 0 AND project = ?",
                    (proj,),
                ).fetchone()[0]
            )
            completed_window = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 1 AND project = ? AND completed_at >= ?",
                    (proj, cutoff),
                ).fetchone()[0]
            )
            overdue_tasks = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 0 AND project = ? AND due_date != '' AND due_date < ?",
                    (proj, today),
                ).fetchone()[0]
            )
            task_rows = conn.execute(
                "SELECT title FROM tasks WHERE project = ? AND created_at >= ? ORDER BY id DESC LIMIT 40",
                (proj, cutoff),
            ).fetchall()
            note_rows = conn.execute(
                "SELECT tag, title FROM notes WHERE project = ? AND created_at >= ? ORDER BY id DESC LIMIT 40",
                (proj, cutoff),
            ).fetchall()
            active_projects = [{"project": _redact_text(proj), "open_tasks": open_tasks}]
            anti_loop_count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM memories WHERE archived = 0 AND kind = 'anti_loop' AND project = ?",
                    (proj,),
                ).fetchone()[0]
            )
            handoff_blockers = int(
                conn.execute(
                    "SELECT COUNT(*) FROM handoffs WHERE project = ? AND created_at >= ? AND TRIM(COALESCE(blockers, '')) != ''",
                    (proj, cutoff),
                ).fetchone()[0]
            )
            stalled_milestones = int(
                conn.execute(
                    """
                    SELECT COUNT(*) FROM milestones m
                    JOIN plans p ON p.id = m.plan_id
                    WHERE p.project = ? AND m.status = 'in_progress'
                      AND m.created_at != '' AND m.created_at < ?
                    """,
                    (proj, week_ago),
                ).fetchone()[0]
            )
        else:
            open_tasks = int(conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 0").fetchone()[0])
            completed_window = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 1 AND completed_at >= ?",
                    (cutoff,),
                ).fetchone()[0]
            )
            overdue_tasks = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 0 AND due_date != '' AND due_date < ?",
                    (today,),
                ).fetchone()[0]
            )
            task_rows = conn.execute(
                "SELECT title FROM tasks WHERE created_at >= ? ORDER BY id DESC LIMIT 60",
                (cutoff,),
            ).fetchall()
            note_rows = conn.execute(
                "SELECT tag, title FROM notes WHERE created_at >= ? ORDER BY id DESC LIMIT 60",
                (cutoff,),
            ).fetchall()
            proj_rows = conn.execute(
                """
                SELECT project, COUNT(*) AS cnt FROM tasks
                WHERE done = 0 AND TRIM(COALESCE(project, '')) != ''
                GROUP BY project ORDER BY cnt DESC LIMIT 6
                """
            ).fetchall()
            active_projects = [
                {"project": _redact_text(str(r["project"])), "open_tasks": int(r["cnt"])}
                for r in proj_rows
            ]
            anti_loop_count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM memories WHERE archived = 0 AND kind = 'anti_loop'"
                ).fetchone()[0]
            )
            handoff_blockers = int(
                conn.execute(
                    "SELECT COUNT(*) FROM handoffs WHERE created_at >= ? AND TRIM(COALESCE(blockers, '')) != ''",
                    (cutoff,),
                ).fetchone()[0]
            )
            stalled_milestones = int(
                conn.execute(
                    "SELECT COUNT(*) FROM milestones WHERE status = 'in_progress' AND created_at != '' AND created_at < ?",
                    (week_ago,),
                ).fetchone()[0]
            )

        try:
            failed_gates = int(
                conn.execute(
                    "SELECT COUNT(*) FROM gate_receipts WHERE UPPER(verdict) != 'PASS' AND created_at >= ?",
                    (cutoff,),
                ).fetchone()[0]
            )
        except Exception:
            failed_gates = 0

        try:
            plan_rows = (
                conn.execute(
                    "SELECT kind, title FROM plans WHERE status = 'active' AND project = ? LIMIT 10",
                    (proj,),
                ).fetchall()
                if proj
                else conn.execute(
                    "SELECT kind, title FROM plans WHERE status = 'active' LIMIT 10"
                ).fetchall()
            )
        except Exception:
            plan_rows = []
    finally:
        conn.close()

    def _collect_tokens(raw: str, weight: int = 1) -> None:
        safe = _redact_text(raw or "")
        if "REDACTED_" in safe:
            return
        for tok in _WORD_RE.findall(_tr_lower(safe)):
            if tok in _STOPWORDS or tok.isdigit():
                continue
            topic_counter[tok] += weight

    for r in task_rows:
        _collect_tokens(str(r["title"]), weight=1)
    for r in note_rows:
        _collect_tokens(str(r["tag"]), weight=2)
    for r in plan_rows:
        _collect_tokens(str(r["kind"]), weight=2)

    # Require weight >= 2 so unique one-off task titles (e.g. a person's name)
    # never surface in top_topics or research_prompts.
    top_topics = [word for word, count in topic_counter.most_common(8) if count >= 2]

    raw_frictions = luma_friction.list_candidates(min_sessions=2, project=proj)[:5]
    recurring_frictions = [
        {
            "project": _redact_text(str(c.get("project") or "")),
            "fingerprint": _redact_text(str(c.get("fingerprint") or "")),
            "session_count": int(c.get("session_count") or 0),
            "total_minutes_lost": int(c.get("total_minutes_lost") or 0),
            "summary": _redact_text(str(c.get("summary") or "")),
        }
        for c in raw_frictions
    ]

    installed_custom = _installed_custom_slugs()
    pending_inbox_count = len(luma_evolve.list_inbox(status="pending"))

    bottlenecks = {
        "open_tasks": open_tasks,
        "completed_in_window": completed_window,
        "overdue_tasks": overdue_tasks,
        "anti_loop_lessons": anti_loop_count,
        "handoff_blockers": handoff_blockers,
        "stalled_milestones": stalled_milestones,
        "failed_gates": failed_gates,
        "recurring_friction_count": len(recurring_frictions),
    }

    topic_hint = ", ".join(top_topics[:4]) if top_topics else domain
    if lang == "en":
        research_prompts = [
            f"Design one lightweight checklist or template tailored to '{domain}' focusing on: {topic_hint}.",
            "Research current best-practice workflows for the top recurring bottleneck and propose one pending rule via luma_evolve_propose.",
        ]
        if recurring_frictions:
            research_prompts.append(
                f"Create a preventive rule for recurring friction '{recurring_frictions[0]['fingerprint']}'."
            )
    else:
        research_prompts = [
            f"'{domain}' alanına ve şu aktif konulara özel hafif bir şablon/skill öner: {topic_hint}.",
            "En sık tekrarlanan tıkanıklık için güncel en iyi pratiği araştır ve luma_evolve_propose ile onaya gönder.",
        ]
        if recurring_frictions:
            research_prompts.append(
                f"'{recurring_frictions[0]['fingerprint']}' sürtünmesini tekrar oluşmadan önleyen kısa bir kural yaz."
            )

    return {
        "ok": True,
        "window_days": window_days,
        "project": _redact_text(proj),
        "profile_summary": profile_summary,
        "top_topics": top_topics,
        "active_projects": active_projects,
        "bottlenecks": bottlenecks,
        "recurring_frictions": recurring_frictions,
        "installed_custom": installed_custom,
        "pending_inbox_count": pending_inbox_count,
        "research_prompts": research_prompts,
    }


def stage_verified_proposal(
    *,
    title: str,
    domain: str,
    kind: str,
    summary: str,
    body: str,
    rationale: str = "",
    slug: str = "",
) -> dict[str, Any]:
    """Validate an AI-generated upgrade proposal (size, NUL, PII, YAML safety, luma-gate) and stage as pending only."""
    title_s = str(title or "").strip()
    domain_s = str(domain or "general").strip()
    kind_s = str(kind or "").strip().lower()
    summary_s = str(summary or "").strip()
    body_s = str(body or "")
    rationale_s = str(rationale or "").strip()
    slug_s = str(slug or "").strip()

    for field_name, field_val in (
        ("title", title_s),
        ("domain", domain_s),
        ("summary", summary_s),
        ("rationale", rationale_s),
        ("body", body_s),
        ("slug", slug_s),
    ):
        if "\x00" in field_val:
            raise ValueError(f"Proposal {field_name} contains NUL byte and was rejected.")
        if _contains_pii_or_secret(field_val):
            raise ValueError(f"Proposal {field_name} contains PII or secret material and was rejected.")

    for single_line_field, val in (("title", title_s), ("domain", domain_s), ("summary", summary_s)):
        if "\n" in val or "\r" in val:
            raise ValueError(f"Proposal {single_line_field} must be a single line.")

    if len(title_s.encode("utf-8")) > 200:
        raise ValueError("Proposal title exceeds 200 bytes.")
    if len(domain_s.encode("utf-8")) > 120:
        raise ValueError("Proposal domain exceeds 120 bytes.")
    if len(summary_s.encode("utf-8")) > 600:
        raise ValueError("Proposal summary exceeds 600 bytes.")
    if len(rationale_s.encode("utf-8")) > 1000:
        raise ValueError("Proposal rationale exceeds 1000 bytes.")
    if len(body_s.encode("utf-8")) > MAX_PROPOSAL_BYTES:
        raise ValueError(f"Proposal body exceeds size limit ({MAX_PROPOSAL_BYTES} bytes).")

    safe_slug = luma_evolve.validate_slug(slug_s if slug_s else luma_evolve.slugify(title_s))
    rendered = body_s
    if kind_s == "skill" and not rendered.lstrip().startswith("---"):
        safe_summary = summary_s.replace('"', '\\"')
        rendered = f'---\nname: {safe_slug}\ndescription: "{safe_summary}"\n---\n\n{rendered}'
    if len(rendered.encode("utf-8")) > MAX_PROPOSAL_BYTES + 2048:
        raise ValueError("Rendered proposal exceeds size limit.")

    with tempfile.TemporaryDirectory(prefix="luma_rd_stage_") as tmp:
        stage = Path(tmp) / "item.md"
        stage.write_text(f"# {title_s}\n\n{rendered}\n", encoding="utf-8")
        scan = luma_gate.scan_repo(Path(tmp))
    gate_score = int(scan.get("score", 0))
    scanned_files = int(scan.get("scanned_files", 0))
    if scanned_files < 1 or not scan.get("passed") or gate_score < 90:
        raise ValueError(
            f"Proposal failed luma-gate safety check (score={gate_score}/100, scanned={scanned_files})."
        )

    proposal = luma_evolve.propose_upgrade(
        title=title_s,
        domain=domain_s,
        kind=kind_s,
        summary=summary_s,
        body=body_s,
        rationale=rationale_s,
        slug=safe_slug,
    )
    return {
        "ok": True,
        "gate_score": gate_score,
        "proposal": proposal,
    }


def _is_safe_existing_target(target_raw: str, base_dir: Path) -> bool:
    if not target_raw:
        return False
    raw_path = Path(target_raw)
    if ".." in raw_path.parts:
        return False
    base_abs = base_dir.absolute()
    base_real = base_dir.resolve()
    target_abs = raw_path.absolute()
    rel = None
    for candidate_base in (base_real, base_abs):
        try:
            rel = target_abs.relative_to(candidate_base)
            break
        except ValueError:
            continue
    if rel is None or ".." in rel.parts:
        return False
    cur = base_real
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            return False
    return cur.is_file()


def review_applied_upgrades(*, min_age_days: int = 14, now_iso: str | None = None) -> dict[str, Any]:
    """Review applied custom upgrades after `min_age_days` and recommend keep/revise/prune."""
    threshold_days = max(0, int(min_age_days))
    now_dt = dt.datetime.fromisoformat(now_iso) if now_iso else dt.datetime.now()
    friction_verification = luma_friction.verify_improvements(
        now_iso=now_dt.isoformat(timespec="seconds")
    )

    applied = luma_evolve.list_inbox(status="applied")
    base_dir = luma_evolve.state_dir()
    items: list[dict[str, Any]] = []
    summary = {"keep": 0, "revise_or_rollback": 0, "prune_or_reapply": 0, "wait": 0}

    conn = luma_memory.get_conn()
    try:
        friction_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT fingerprint, occurred_at FROM friction_events ORDER BY occurred_at DESC"
            ).fetchall()
        ]
    finally:
        conn.close()

    for prop in applied:
        applied_at = str(prop.get("applied_at") or "")
        age_days = 0
        if applied_at:
            try:
                age_days = max(0, (now_dt - dt.datetime.fromisoformat(applied_at)).days)
            except ValueError:
                age_days = 0

        slug = str(prop.get("slug") or "")
        target_ok = _is_safe_existing_target(str(prop.get("target_path") or ""), base_dir)
        recurred = False
        if slug.startswith("fix-") and applied_at:
            for ev in friction_rows:
                ev_slug = luma_evolve.slugify(f"fix-{ev['fingerprint']}")
                if ev_slug == slug and str(ev["occurred_at"]) > applied_at:
                    recurred = True
                    break

        if not target_ok:
            rec = "prune_or_reapply"
        elif recurred:
            rec = "revise_or_rollback"
        elif age_days < threshold_days:
            rec = "wait"
        else:
            rec = "keep"

        summary[rec] += 1
        items.append(
            {
                "id": str(prop.get("id") or ""),
                "slug": slug,
                "kind": str(prop.get("kind") or ""),
                "title": str(prop.get("title") or ""),
                "applied_at": applied_at,
                "age_days": age_days,
                "target_exists": target_ok,
                "linked_friction_recurred": recurred,
                "recommendation": rec,
                "snapshot_id": str(prop.get("snapshot_id") or ""),
            }
        )

    return {
        "ok": True,
        "min_age_days": threshold_days,
        "reviewed_count": len(items),
        "summary": summary,
        "items": items,
        "friction_verification": friction_verification,
    }


def format_brief(brief: dict[str, Any]) -> str:
    ps = brief["profile_summary"]
    b = brief["bottlenecks"]
    lines = [
        f"Luma Evolve R&D Brief ({brief['window_days']}d) — domain={ps['domain']}, level={ps['skill_level']}, lang={ps['language']}",
        f"Topics: {', '.join(brief['top_topics']) if brief['top_topics'] else '—'}",
        f"Signals: open={b['open_tasks']}, done={b['completed_in_window']}, overdue={b['overdue_tasks']}, "
        f"blockers={b['handoff_blockers']}, stalled_milestones={b['stalled_milestones']}, "
        f"anti_loop={b['anti_loop_lessons']}, failed_gates={b['failed_gates']}, frictions={b['recurring_friction_count']}",
    ]
    if brief["research_prompts"]:
        lines.append("Next R&D prompts:")
        for p in brief["research_prompts"]:
            lines.append(f"- {p}")
    return "\n".join(lines) + "\n"


def format_review(review: dict[str, Any]) -> str:
    s = review["summary"]
    lines = [
        f"Luma Evolve Review (min {review['min_age_days']}d) — {review['reviewed_count']} applied item(s)",
        f"keep={s['keep']} | revise_or_rollback={s['revise_or_rollback']} | "
        f"prune_or_reapply={s['prune_or_reapply']} | wait={s['wait']}",
    ]
    for item in review["items"]:
        lines.append(
            f"- [{item['recommendation']}] {item['id']} ({item['kind']}, {item['age_days']}d) — {item['title']}"
        )
    return "\n".join(lines) + "\n"
