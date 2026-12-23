#!/usr/bin/env python3
"""Luma Evolve — Safe personal R&D inbox, snapshots, and isolated custom upgrades.

Design rule: research and proposals are strictly separated from execution.
This module never executes shell commands embedded inside proposal text.
All user-specific skills, templates, and rules live outside the shared Git core
under <LUMA_LIFE_HOME>/custom-*.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path
from typing import Any

VALID_KINDS = ("skill", "template", "rule")
VALID_STATUSES = ("pending", "applied", "rejected")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,64}$")


def state_dir() -> Path:
    custom = os.environ.get("LUMA_LIFE_HOME")
    base = Path(custom).expanduser() if custom else (Path.home() / ".luma-life")
    base.mkdir(parents=True, exist_ok=True)
    return base


def evolve_dir() -> Path:
    path = state_dir() / "evolve"
    path.mkdir(parents=True, exist_ok=True)
    return path


def inbox_dir() -> Path:
    path = evolve_dir() / "inbox"
    path.mkdir(parents=True, exist_ok=True)
    return path


def snapshots_dir() -> Path:
    path = evolve_dir() / "snapshots"
    path.mkdir(parents=True, exist_ok=True)
    return path


def now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    if len(cleaned) < 2:
        cleaned = f"item-{cleaned or 'custom'}"
    return cleaned[:48].strip("-")


def validate_slug(slug: str) -> str:
    s = slug.strip().lower()
    if not SLUG_RE.match(s):
        raise ValueError(f"Invalid slug '{slug}'. Use lowercase letters, digits, and hyphens (2-49 chars).")
    return s


def validate_id(item_id: str) -> str:
    clean = item_id.strip()
    if not ID_RE.match(clean):
        raise ValueError(f"Invalid identifier '{item_id}'.")
    return clean


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".luma.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _proposal_path(proposal_id: str) -> Path:
    return inbox_dir() / f"{validate_id(proposal_id)}.json"


def target_path_for(kind: str, slug: str) -> Path:
    safe_slug = validate_slug(slug)
    base = state_dir()
    if kind == "skill":
        return base / "custom-skills" / safe_slug / "SKILL.md"
    if kind == "template":
        return base / "custom-templates" / f"{safe_slug}.md"
    if kind == "rule":
        return base / "custom-rules" / f"{safe_slug}.md"
    raise ValueError(f"Invalid proposal kind '{kind}'. Choose one of: {', '.join(VALID_KINDS)}.")


def propose_upgrade(
    *,
    title: str,
    domain: str,
    kind: str,
    summary: str,
    body: str,
    rationale: str = "",
    slug: str = "",
    deterministic_id: bool = False,
) -> dict[str, Any]:
    title_clean = title.strip()
    if not title_clean:
        raise ValueError("Proposal title cannot be empty.")
    kind_clean = kind.strip().lower()
    if kind_clean not in VALID_KINDS:
        raise ValueError(f"Invalid kind '{kind}'. Choose one of: {', '.join(VALID_KINDS)}.")
    summary_clean = summary.strip()
    if not summary_clean:
        raise ValueError("Proposal summary cannot be empty.")
    if not body.strip():
        raise ValueError("Proposal body cannot be empty.")

    safe_slug = validate_slug(slug if slug else slugify(title_clean))
    if deterministic_id:
        proposal_id = safe_slug
        target = _proposal_path(proposal_id)
        if target.exists():
            return load_proposal(proposal_id)
    else:
        stamp = dt.datetime.now().strftime("%Y%m%d%H%M%S")
        proposal_id = f"{stamp}-{safe_slug}"[:64]
        counter = 1
        while _proposal_path(proposal_id).exists():
            proposal_id = f"{stamp}-{safe_slug[:40]}-{counter}"
            counter += 1
        target = _proposal_path(proposal_id)

    proposal: dict[str, Any] = {
        "id": proposal_id,
        "slug": safe_slug,
        "title": title_clean,
        "domain": domain.strip().lower() or "general",
        "kind": kind_clean,
        "summary": summary_clean,
        "rationale": rationale.strip(),
        "body": body,
        "status": "pending",
        "created_at": now_iso(),
        "applied_at": "",
        "snapshot_id": "",
        "target_path": "",
    }
    encoded = json.dumps(proposal, indent=2, ensure_ascii=False) + "\n"
    if deterministic_id:
        # Atomic exclusive create prevents duplicate proposals under concurrent calls
        try:
            fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(encoded)
        except FileExistsError:
            return load_proposal(proposal_id)
    else:
        _atomic_write_text(target, encoded)
    return proposal


def list_inbox(status: str | None = None) -> list[dict[str, Any]]:
    if status is not None and status not in VALID_STATUSES:
        raise ValueError(f"Invalid status '{status}'. Choose one of: {', '.join(VALID_STATUSES)}.")
    items: list[dict[str, Any]] = []
    for path in sorted(inbox_dir().glob("*.json"), reverse=True):
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(obj, dict):
            continue
        if status and obj.get("status") != status:
            continue
        items.append(obj)
    return items


def load_proposal(proposal_id: str) -> dict[str, Any]:
    path = _proposal_path(proposal_id)
    if not path.is_file():
        raise ValueError(f"Proposal not found: {proposal_id}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Proposal file is corrupted: {proposal_id}")
    return data


def create_snapshot(label: str = "auto") -> dict[str, Any]:
    safe_label = slugify(label)[:24]
    stamp = dt.datetime.now().strftime("%Y%m%d%H%M%S%f")
    snap_id = f"snap-{stamp}-{safe_label}"
    snap_zip = snapshots_dir() / f"{snap_id}.zip"
    base = state_dir()

    with tempfile.TemporaryDirectory(dir=str(snapshots_dir())) as tmp_dir:
        tmp = Path(tmp_dir)
        tmp_zip = tmp / "snapshot.zip"
        with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            entries: list[str] = []
            prof = base / "profile.json"
            if prof.is_file() and not prof.is_symlink():
                zf.write(prof, "profile.json")
                entries.append("profile.json")

            db_file = base / "luma.db"
            if db_file.is_file() and not db_file.is_symlink():
                db_copy = tmp / "luma.db"
                with closing(sqlite3.connect(str(db_file))) as src, closing(sqlite3.connect(str(db_copy))) as dst:
                    src.backup(dst)
                zf.write(db_copy, "luma.db")
                entries.append("luma.db")

            for folder_name in ("custom-skills", "custom-templates", "custom-rules", "vault"):
                folder = base / folder_name
                if not folder.is_dir() or folder.is_symlink():
                    continue
                for item in folder.rglob("*"):
                    if item.is_file() and not item.is_symlink():
                        rel = str(item.relative_to(base))
                        zf.write(item, rel)
                        entries.append(rel)

            manifest = {
                "format": "luma-snapshot-v1",
                "id": snap_id,
                "label": safe_label,
                "created_at": now_iso(),
                "entries": entries,
            }
            zf.writestr(".luma-snapshot.json", json.dumps(manifest, indent=2) + "\n")

        with zipfile.ZipFile(tmp_zip, "r") as zf:
            bad = zf.testzip()
            if bad:
                raise ValueError(f"Snapshot integrity check failed on {bad}")
        os.replace(tmp_zip, snap_zip)

    return {"id": snap_id, "path": str(snap_zip), "created_at": now_iso()}


def ai_skill_roots(home: Path | None = None) -> list[Path]:
    env_home = os.environ.get("LUMA_AI_HOME")
    base = home if home is not None else (Path(env_home).expanduser() if env_home else Path.home())
    candidates = [
        base / ".agents" / "skills",
        base / ".claude" / "skills",
        base / ".codeium" / "windsurf" / "skills",
    ]
    return [c for c in candidates if c.is_dir()]


def link_custom_skill(slug: str, skill_dir: Path) -> list[str]:
    safe_slug = validate_slug(slug)
    linked: list[str] = []
    for root in ai_skill_roots():
        dst = root / safe_slug
        if dst.is_symlink():
            try:
                raw_target = Path(os.readlink(dst))
                if raw_target.resolve() == skill_dir.resolve():
                    linked.append(str(dst))
                    continue
                if str(state_dir() / "custom-skills") in str(raw_target):
                    dst.unlink()
                else:
                    continue
            except OSError:
                continue
        elif dst.exists():
            continue
        try:
            dst.symlink_to(skill_dir)
            linked.append(str(dst))
        except OSError:
            continue
    return linked


def unlink_orphaned_custom_skills() -> list[str]:
    removed: list[str] = []
    custom_raw = str(state_dir() / "custom-skills")
    custom_resolved = str((state_dir() / "custom-skills").resolve())
    for root in ai_skill_roots():
        for entry in root.iterdir():
            if not entry.is_symlink():
                continue
            try:
                raw_target = os.readlink(entry)
                target_resolved = str(Path(raw_target).resolve())
                is_owned = (custom_raw in raw_target) or (custom_resolved in target_resolved)
                if is_owned and not entry.exists():
                    entry.unlink()
                    removed.append(str(entry))
            except OSError:
                continue
    return removed


DOMAIN_PACKS: dict[str, dict[str, str]] = {
    "biochemistry": {
        "slug": "domain-biochemistry-lab",
        "title": "Biochemistry Paper & Assay Pack",
        "summary": "Structured literature summaries, DOI verification, and lab protocol checklists.",
        "body": (
            "# Biochemistry Paper & Assay Pack\n\n"
            "When summarizing papers or experimental protocols:\n"
            "1. Extract Objective, Method, Key Results, Controls, and Limitations.\n"
            "2. Highlight missing controls, statistical power gaps, or unverified DOI/citations.\n"
            "3. Convert lab procedures into a numbered safety-first checklist with units verified.\n"
        ),
    },
    "game-dev": {
        "slug": "domain-game-dev-studio",
        "title": "Game Design & Milestone Pack",
        "summary": "1-page GDD outlines, core-loop review, asset naming rules, and playtest bug triage.",
        "body": (
            "# Game Design & Milestone Pack\n\n"
            "When planning or reviewing game projects:\n"
            "1. Frame ideas with a 1-page GDD: Fantasy, Core Loop, Controls, Win/Fail, Vertical Slice.\n"
            "2. Split bug lists into Blocker, Gameplay Feel, Visual/Audio, and Polish.\n"
            "3. Suggest clean snake_case asset naming and folder structure before moving files.\n"
        ),
    },
    "journalism": {
        "slug": "domain-journalism-newsroom",
        "title": "Newsroom Fact-Check & Source Pack",
        "summary": "Claim/source verification matrix, interview quote cleanup, and neutral draft structure.",
        "body": (
            "# Newsroom Fact-Check & Source Pack\n\n"
            "When processing interviews, tips, or drafts:\n"
            "1. Separate verified facts, attributed claims, and unconfirmed leads in a table.\n"
            "2. Flag single-source assertions that need a second independent confirmation.\n"
            "3. Draft clear, neutral inverted-pyramid summaries without loaded language.\n"
        ),
    },
    "software": {
        "slug": "domain-software-delivery",
        "title": "Clean Delivery & Debug Pack",
        "summary": "Root-cause debugging checklist, regression test framing, and concise PR summaries.",
        "body": (
            "# Clean Delivery & Debug Pack\n\n"
            "When debugging or shipping code:\n"
            "1. Reproduce the bug, state root cause in 1-2 lines, then apply the minimal fix.\n"
            "2. Add or run at least one focused test proving the fix and report real output.\n"
            "3. Summarize changes as What / Why / Verified / Risks.\n"
        ),
    },
    "student": {
        "slug": "domain-student-sprint",
        "title": "Study & Exam Sprint Pack",
        "summary": "Active-recall flashcards, plain-language analogies, and deadline sprint planning.",
        "body": (
            "# Study & Exam Sprint Pack\n\n"
            "When explaining coursework or planning exams:\n"
            "1. Lead with a plain-language analogy, then give the formal definition.\n"
            "2. End every topic summary with 3 quick active-recall self-test questions.\n"
            "3. Break upcoming exams into manageable daily sprints by weight and difficulty.\n"
        ),
    },
}


def preview_upgrades(profile: dict[str, Any], db_file: Path) -> list[dict[str, Any]]:
    """Read-only upgrade analysis. Returns candidate proposals without writing to disk."""
    existing_slugs = {str(item.get("slug", "")) for item in list_inbox()}
    candidates: list[dict[str, Any]] = []
    domain = str(profile.get("domain", "general")).strip().lower()
    level = str(profile.get("skill_level", "beginner")).strip().lower()
    lang = str(profile.get("language", "tr")).strip().lower()

    pack = DOMAIN_PACKS.get(domain)
    if not pack:
        for key, candidate in DOMAIN_PACKS.items():
            if (
                key in domain
                or (key == "biochemistry" and "biyo" in domain)
                or (key == "game-dev" and "oyun" in domain)
                or (key == "journalism" and "gazet" in domain)
                or (key == "student" and ("ogren" in domain or "öğren" in domain))
            ):
                pack = candidate
                break
    if pack and pack["slug"] not in existing_slugs:
        candidates.append({
            "slug": pack["slug"],
            "title": pack["title"],
            "domain": domain,
            "kind": "skill",
            "summary": pack["summary"],
            "rationale": f"Matched your local profile domain '{domain}'.",
            "body": pack["body"],
        })
        existing_slugs.add(pack["slug"])

    if level == "beginner" and "prompt-coach-cheatsheet" not in existing_slugs:
        body = (
            "# Prompt Coach Cheatsheet\n\n"
            "Use any of these 3 simple formulas:\n"
            "- **Compare:** Compare A, B, and C in a short table with sources.\n"
            "- **Organize:** Check this folder and show a safe plan before moving anything.\n"
            "- **Learn:** Explain [topic] like I am new, using one everyday example.\n"
            if lang == "en"
            else "# Hızlı İstem Rehberi\n\n"
            "Şu 3 basit kalıpla her işi hızlıca yaptırabilirsin:\n"
            "- **Karşılaştır:** A, B ve C'yi güncel kaynaklı kısa tabloda karşılaştır.\n"
            "- **Düzenle:** Bu klasörü incele ve hiçbir şeyi taşımadan güvenli plan göster.\n"
            "- **Öğren:** [konu] başlığını sıfırdan günlük bir örnekle anlat.\n"
        )
        candidates.append({
            "slug": "prompt-coach-cheatsheet",
            "title": "Prompt Coach Cheatsheet",
            "domain": domain,
            "kind": "template",
            "summary": "3 everyday prompt templates tailored for non-technical users.",
            "rationale": "Your profile skill_level is set to 'beginner'.",
            "body": body,
        })
        existing_slugs.add("prompt-coach-cheatsheet")

    if db_file.is_file() and not db_file.is_symlink():
        try:
            today = dt.date.today().isoformat()
            with closing(sqlite3.connect(str(db_file), timeout=5.0)) as conn:
                overdue = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM tasks WHERE done = 0 AND due_date != '' AND due_date < ?",
                        (today,),
                    ).fetchone()[0]
                )
        except sqlite3.Error:
            overdue = 0
        if overdue >= 2 and "focus-triage-rule" not in existing_slugs:
            candidates.append({
                "slug": "focus-triage-rule",
                "title": "Overdue Task Focus Rule",
                "domain": domain,
                "kind": "rule",
                "summary": f"Detected {overdue} overdue tasks; prioritize top 3 quick wins first.",
                "rationale": "Derived locally from task due-date counts (zero data leaves device).",
                "body": (
                    "# Overdue Task Focus Rule\n\n"
                    "Whenever planning a day with overdue tasks:\n"
                    "1. Pick at most 3 overdue items to finish or reschedule today.\n"
                    "2. Defer non-urgent new tasks until the backlog clears.\n"
                ),
            })
            existing_slugs.add("focus-triage-rule")

        # Closed-loop real-life evolution signals (strictly read-only)
        try:
            with closing(sqlite3.connect(str(db_file), timeout=5.0)) as conn:
                blocker_count = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM handoffs WHERE TRIM(COALESCE(blockers, '')) != ''"
                    ).fetchone()[0]
                )
        except sqlite3.Error:
            blocker_count = 0
        if blocker_count >= 2 and "blocker-unblock-checklist" not in existing_slugs:
            candidates.append({
                "slug": "blocker-unblock-checklist",
                "title": "Blocker Unblock Checklist",
                "domain": domain,
                "kind": "rule",
                "summary": f"Detected {blocker_count} handoffs with blockers; apply a 3-step unblock ritual.",
                "rationale": "Derived locally from recurring handoff blockers (zero data leaves device).",
                "body": (
                    "# Blocker Unblock Checklist\n\n"
                    "When a session ends with a blocker:\n"
                    "1. Name the single smallest question or missing input blocking progress.\n"
                    "2. Time-box one reversible experiment (<= 15 min) or pivot to the next unblocked milestone.\n"
                    "3. Record the decision in Luma Memory (`anti_loop` / `lesson`) once resolved.\n"
                ),
            })
            existing_slugs.add("blocker-unblock-checklist")

        try:
            week_ago = (dt.date.today() - dt.timedelta(days=7)).isoformat()
            with closing(sqlite3.connect(str(db_file), timeout=5.0)) as conn:
                in_prog_count = int(
                    conn.execute("SELECT COUNT(*) FROM milestones WHERE status = 'in_progress'").fetchone()[0]
                )
                stalled_7d = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM milestones WHERE status = 'in_progress' AND created_at != '' AND created_at < ?",
                        (week_ago,),
                    ).fetchone()[0]
                )
        except sqlite3.Error:
            in_prog_count, stalled_7d = 0, 0
        if (in_prog_count >= 2 or stalled_7d >= 1) and "milestone-slicing-guide" not in existing_slugs:
            candidates.append({
                "slug": "milestone-slicing-guide",
                "title": "Milestone Slicing Guide",
                "domain": domain,
                "kind": "template",
                "summary": f"Detected {in_prog_count} active / {stalled_7d} older in-progress milestone(s); slice into 1-session wins.",
                "rationale": "Derived locally from milestone progress timestamps (zero data leaves device).",
                "body": (
                    "# Milestone Slicing Guide\n\n"
                    "When a milestone stays `in_progress` too long:\n"
                    "1. Split it into 2-3 shippable sub-tasks that each finish in one short session.\n"
                    "2. Keep only ONE milestone `in_progress` per project at a time.\n"
                    "3. Promote the next concrete step with `milestone-to-task` before ending the session.\n"
                ),
            })
            existing_slugs.add("milestone-slicing-guide")

        try:
            with closing(sqlite3.connect(str(db_file), timeout=5.0)) as conn:
                anti_loops = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM memories WHERE archived = 0 AND kind = 'anti_loop'"
                    ).fetchone()[0]
                )
                failed_gates = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM gate_receipts WHERE UPPER(verdict) != 'PASS'"
                    ).fetchone()[0]
                )
        except sqlite3.Error:
            anti_loops, failed_gates = 0, 0
        if (anti_loops >= 2 or failed_gates >= 1) and "preflight-guard-rule" not in existing_slugs:
            candidates.append({
                "slug": "preflight-guard-rule",
                "title": "Preflight Guard Rule",
                "domain": domain,
                "kind": "rule",
                "summary": f"Detected {anti_loops} anti-loop lesson(s) and {failed_gates} non-PASS gate receipt(s).",
                "rationale": "Derived locally from memory lessons and gate verification history (zero data leaves device).",
                "body": (
                    "# Preflight Guard Rule\n\n"
                    "Before committing or closing a session:\n"
                    "1. Check `luma_bootstrap` anti-loop lessons for the active project.\n"
                    "2. Run `luma-gate scan .` and fix any findings before shipping.\n"
                    "3. Close with `luma-life pulse close` so the next session resumes cleanly.\n"
                ),
            })
            existing_slugs.add("preflight-guard-rule")

    return candidates


def analyze_and_propose(profile: dict[str, Any], db_file: Path) -> list[dict[str, Any]]:
    """Run read-only analysis and idempotently stage each candidate into the inbox."""
    candidates = preview_upgrades(profile, db_file)
    created: list[dict[str, Any]] = []
    for cand in candidates:
        existed = _proposal_path(cand["slug"]).exists()
        prop = propose_upgrade(
            title=cand["title"],
            domain=cand["domain"],
            kind=cand["kind"],
            summary=cand["summary"],
            rationale=cand["rationale"],
            body=cand["body"],
            slug=cand["slug"],
            deterministic_id=True,
        )
        if not existed:
            created.append(prop)
    return created


def apply_proposal(proposal_id: str) -> dict[str, Any]:
    proposal = load_proposal(proposal_id)
    if proposal.get("status") != "pending":
        raise ValueError(f"Proposal '{proposal_id}' is already '{proposal.get('status')}'.")

    dest = target_path_for(str(proposal["kind"]), str(proposal["slug"]))
    base_real = state_dir().resolve()
    rel_dest = dest.absolute().relative_to(state_dir().absolute())
    cur_check = base_real
    for part in rel_dest.parts:
        cur_check = cur_check / part
        if cur_check.is_symlink():
            raise ValueError(f"Refusing to write through symlink: {part}")

    snapshot = create_snapshot(f"apply-{proposal['slug']}")

    content = str(proposal["body"])
    if proposal["kind"] == "skill" and not content.lstrip().startswith("---"):
        clean_summary = " ".join(str(proposal.get("summary") or "").splitlines()).replace('"', '\\"')
        header = (
            "---\n"
            f"name: {proposal['slug']}\n"
            f'description: "{clean_summary}"\n'
            "---\n\n"
        )
        content = header + content
    if not content.endswith("\n"):
        content += "\n"

    _atomic_write_text(dest, content)

    linked_to: list[str] = []
    if proposal["kind"] == "skill":
        linked_to = link_custom_skill(str(proposal["slug"]), dest.parent)

    proposal["status"] = "applied"
    proposal["applied_at"] = now_iso()
    proposal["snapshot_id"] = snapshot["id"]
    proposal["target_path"] = str(dest)
    proposal["linked_to"] = linked_to
    _atomic_write_text(_proposal_path(proposal_id), json.dumps(proposal, indent=2, ensure_ascii=False) + "\n")
    return {"proposal": proposal, "snapshot": snapshot, "target": str(dest), "linked_to": linked_to}


def reject_proposal(proposal_id: str) -> dict[str, Any]:
    proposal = load_proposal(proposal_id)
    if proposal.get("status") == "applied":
        raise ValueError(f"Proposal '{proposal_id}' is already applied. Roll back its snapshot instead.")
    proposal["status"] = "rejected"
    _atomic_write_text(_proposal_path(proposal_id), json.dumps(proposal, indent=2, ensure_ascii=False) + "\n")
    return proposal


MAX_RESTORE_BYTES = 100 * 1024 * 1024  # 100 MB safety ceiling
EXACT_RESTORE_FILES = {"profile.json", "luma.db", ".luma-snapshot.json"}
ALLOWED_RESTORE_DIRS = ("custom-skills/", "custom-templates/", "custom-rules/", "vault/")


def _is_allowed_restore_entry(norm_name: str) -> bool:
    if norm_name in EXACT_RESTORE_FILES:
        return True
    return any(norm_name.startswith(prefix) and len(norm_name) > len(prefix) for prefix in ALLOWED_RESTORE_DIRS)


def restore_archive(zip_path: Path, *, snapshot_id: str = "") -> dict[str, Any]:
    """Single atomic, validated restore service shared by CLI restore and rollback."""
    if not zip_path.is_file():
        raise ValueError(f"Backup archive not found: {zip_path}")

    base = state_dir()
    with zipfile.ZipFile(zip_path, "r") as zf:
        if zf.testzip():
            raise ValueError("Backup archive failed integrity check.")
        infos = zf.infolist()
        if not infos:
            raise ValueError("Refusing to restore an empty backup archive.")

        total_bytes = 0
        file_names: list[str] = []
        for info in infos:
            norm = info.filename.replace("\\", "/")
            is_symlink = ((info.external_attr >> 16) & 0o170000) == 0o120000
            if is_symlink or norm.startswith("/") or ".." in Path(norm).parts:
                raise ValueError(f"Unsafe archive entry blocked: {info.filename}")
            if info.is_dir():
                continue
            if not _is_allowed_restore_entry(norm):
                raise ValueError(f"Unexpected archive entry blocked: {info.filename}")
            total_bytes += int(info.file_size)
            if total_bytes > MAX_RESTORE_BYTES:
                raise ValueError("Backup archive exceeds maximum safe uncompressed size.")
            file_names.append(norm)

        if not file_names:
            raise ValueError("Refusing to restore an archive with no valid files.")
        has_manifest = ".luma-snapshot.json" in file_names
        data_files = [f for f in file_names if f != ".luma-snapshot.json"]
        if not data_files and not has_manifest:
            raise ValueError("Refusing to restore an empty backup archive.")

        with tempfile.TemporaryDirectory(dir=str(evolve_dir())) as staging_root:
            stage = Path(staging_root) / "stage"
            rollback = Path(staging_root) / "rollback"
            stage.mkdir(parents=True, exist_ok=True)
            rollback.mkdir(parents=True, exist_ok=True)

            # Extract & validate everything in staging BEFORE touching live files
            for info in infos:
                if info.is_dir():
                    continue
                norm = info.filename.replace("\\", "/")
                target = (stage / norm).resolve()
                stage_resolved = stage.resolve()
                if stage_resolved not in target.parents:
                    raise ValueError(f"Archive path escape blocked: {info.filename}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)

            staged_manifest = stage / ".luma-snapshot.json"
            if staged_manifest.is_file():
                try:
                    m_obj = json.loads(staged_manifest.read_text(encoding="utf-8"))
                    if not isinstance(m_obj, dict) or m_obj.get("format") != "luma-snapshot-v1":
                        raise ValueError("Invalid snapshot manifest format.")
                except (OSError, ValueError) as exc:
                    raise ValueError(f"Invalid snapshot manifest: {exc}") from exc
                staged_manifest.unlink()

            staged_db = stage / "luma.db"
            if staged_db.is_file():
                try:
                    with closing(sqlite3.connect(str(staged_db))) as check_conn:
                        check = check_conn.execute("PRAGMA integrity_check").fetchone()
                        if not check or check[0] != "ok":
                            raise ValueError("Staged SQLite database failed integrity_check.")
                except sqlite3.Error as exc:
                    raise ValueError(f"Staged SQLite database is invalid: {exc}") from exc

            staged_prof = stage / "profile.json"
            if staged_prof.is_file():
                try:
                    parsed = json.loads(staged_prof.read_text(encoding="utf-8"))
                    if not isinstance(parsed, dict):
                        raise ValueError("profile.json must be a JSON object.")
                except (OSError, ValueError) as exc:
                    raise ValueError(f"Staged profile.json is invalid: {exc}") from exc

            # Save live rollback copy before swapping
            live_items = ("profile.json", "luma.db", "custom-skills", "custom-templates", "custom-rules", "vault")
            for name in live_items:
                src = base / name
                if src.is_dir() and not src.is_symlink():
                    shutil.copytree(src, rollback / name)
                elif src.is_file() and not src.is_symlink():
                    shutil.copy2(src, rollback / name)

            try:
                for folder_name in ("custom-skills", "custom-templates", "custom-rules", "vault"):
                    folder = base / folder_name
                    if folder.is_dir() and not folder.is_symlink():
                        shutil.rmtree(folder)
                if "profile.json" not in file_names and (base / "profile.json").exists():
                    (base / "profile.json").unlink()
                for extracted in stage.rglob("*"):
                    if not extracted.is_file():
                        continue
                    rel = extracted.relative_to(stage)
                    dest = base / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(extracted, dest)
            except Exception:
                # Revert live state if swap fails mid-way
                for name in live_items:
                    dst = base / name
                    rb_src = rollback / name
                    if dst.is_dir() and not dst.is_symlink():
                        shutil.rmtree(dst)
                    elif dst.is_file() and not dst.is_symlink():
                        dst.unlink()
                    if rb_src.is_dir():
                        shutil.copytree(rb_src, dst)
                    elif rb_src.is_file():
                        shutil.copy2(rb_src, dst)
                raise

    unlinked = unlink_orphaned_custom_skills()
    return {
        "snapshot_id": snapshot_id or zip_path.stem,
        "restored_entries": len(file_names),
        "unlinked_skills": unlinked,
        "restored_at": now_iso(),
    }


def rollback_snapshot(snapshot_id: str) -> dict[str, Any]:
    safe_id = validate_id(snapshot_id)
    snap_zip = snapshots_dir() / f"{safe_id}.zip"
    if not snap_zip.is_file():
        raise ValueError(f"Snapshot not found: {snapshot_id}")
    return restore_archive(snap_zip, snapshot_id=safe_id)
