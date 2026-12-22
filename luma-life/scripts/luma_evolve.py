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
    stamp = dt.datetime.now().strftime("%Y%m%d%H%M%S")
    proposal_id = f"{stamp}-{safe_slug}"[:64]

    counter = 1
    while _proposal_path(proposal_id).exists():
        proposal_id = f"{stamp}-{safe_slug[:40]}-{counter}"
        counter += 1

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
    _atomic_write_text(_proposal_path(proposal_id), json.dumps(proposal, indent=2, ensure_ascii=False) + "\n")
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
            prof = base / "profile.json"
            if prof.is_file() and not prof.is_symlink():
                zf.write(prof, "profile.json")

            db_file = base / "luma.db"
            if db_file.is_file() and not db_file.is_symlink():
                db_copy = tmp / "luma.db"
                with sqlite3.connect(str(db_file)) as src, sqlite3.connect(str(db_copy)) as dst:
                    src.backup(dst)
                zf.write(db_copy, "luma.db")

            for folder_name in ("custom-skills", "custom-templates", "custom-rules"):
                folder = base / folder_name
                if not folder.is_dir() or folder.is_symlink():
                    continue
                for item in folder.rglob("*"):
                    if item.is_file() and not item.is_symlink():
                        zf.write(item, str(item.relative_to(base)))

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


def analyze_and_propose(profile: dict[str, Any], db_file: Path) -> list[dict[str, Any]]:
    existing_slugs = {str(item.get("slug", "")) for item in list_inbox()}
    created: list[dict[str, Any]] = []
    domain = str(profile.get("domain", "general")).strip().lower()
    level = str(profile.get("skill_level", "beginner")).strip().lower()
    lang = str(profile.get("language", "tr")).strip().lower()

    # 1. Domain pack match
    pack = DOMAIN_PACKS.get(domain)
    if not pack:
        for key, candidate in DOMAIN_PACKS.items():
            if key in domain or (key == "biochemistry" and "biyo" in domain) or (key == "game-dev" and "oyun" in domain) or (key == "journalism" and "gazet" in domain) or (key == "student" and ("ogren" in domain or "öğren" in domain)):
                pack = candidate
                break
    if pack and pack["slug"] not in existing_slugs:
        created.append(
            propose_upgrade(
                title=pack["title"],
                domain=domain,
                kind="skill",
                summary=pack["summary"],
                rationale=f"Matched your local profile domain '{domain}'.",
                body=pack["body"],
                slug=pack["slug"],
            )
        )
        existing_slugs.add(pack["slug"])

    # 2. Beginner prompt coach template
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
        created.append(
            propose_upgrade(
                title="Prompt Coach Cheatsheet",
                domain=domain,
                kind="template",
                summary="3 everyday prompt templates tailored for non-technical users.",
                rationale="Your profile skill_level is set to 'beginner'.",
                body=body,
                slug="prompt-coach-cheatsheet",
            )
        )
        existing_slugs.add("prompt-coach-cheatsheet")

    # 3. Inspect local SQLite for overdue-task bottleneck (privacy-safe: counts only)
    if db_file.is_file() and not db_file.is_symlink():
        try:
            today = dt.date.today().isoformat()
            with sqlite3.connect(str(db_file)) as conn:
                overdue = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM tasks WHERE done = 0 AND due_date != '' AND due_date < ?",
                        (today,),
                    ).fetchone()[0]
                )
        except sqlite3.Error:
            overdue = 0
        if overdue >= 2 and "focus-triage-rule" not in existing_slugs:
            created.append(
                propose_upgrade(
                    title="Overdue Task Focus Rule",
                    domain=domain,
                    kind="rule",
                    summary=f"Detected {overdue} overdue tasks; prioritize top 3 quick wins first.",
                    rationale="Derived locally from task due-date counts (zero data leaves device).",
                    body=(
                        "# Overdue Task Focus Rule\n\n"
                        "Whenever planning a day with overdue tasks:\n"
                        "1. Pick at most 3 overdue items to finish or reschedule today.\n"
                        "2. Defer non-urgent new tasks until the backlog clears.\n"
                    ),
                    slug="focus-triage-rule",
                )
            )
            existing_slugs.add("focus-triage-rule")

    return created


def apply_proposal(proposal_id: str) -> dict[str, Any]:
    proposal = load_proposal(proposal_id)
    if proposal.get("status") != "pending":
        raise ValueError(f"Proposal '{proposal_id}' is already '{proposal.get('status')}'.")

    dest = target_path_for(str(proposal["kind"]), str(proposal["slug"]))
    snapshot = create_snapshot(f"apply-{proposal['slug']}")

    content = str(proposal["body"])
    if proposal["kind"] == "skill" and not content.lstrip().startswith("---"):
        header = (
            "---\n"
            f"name: {proposal['slug']}\n"
            f"description: {proposal['summary']}\n"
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


def rollback_snapshot(snapshot_id: str) -> dict[str, Any]:
    safe_id = validate_id(snapshot_id)
    snap_zip = snapshots_dir() / f"{safe_id}.zip"
    if not snap_zip.is_file():
        raise ValueError(f"Snapshot not found: {snapshot_id}")

    base = state_dir()
    allowed_prefixes = ("profile.json", "luma.db", "custom-skills/", "custom-templates/", "custom-rules/")

    with zipfile.ZipFile(snap_zip, "r") as zf:
        names = zf.namelist()
        for name in names:
            norm = name.replace("\\", "/")
            if norm.startswith("/") or ".." in Path(norm).parts:
                raise ValueError(f"Unsafe archive entry blocked: {name}")
            if not any(norm == p or norm.startswith(p) for p in allowed_prefixes):
                raise ValueError(f"Unexpected archive entry blocked: {name}")

        # Clean custom folders so files created after snapshot are removed
        for folder_name in ("custom-skills", "custom-templates", "custom-rules"):
            folder = base / folder_name
            if folder.is_dir() and not folder.is_symlink():
                shutil.rmtree(folder)

        # If profile.json was not in snapshot, remove any post-snapshot profile
        if "profile.json" not in names and (base / "profile.json").exists():
            (base / "profile.json").unlink()

        with tempfile.TemporaryDirectory(dir=str(evolve_dir())) as tmp_dir:
            tmp = Path(tmp_dir)
            zf.extractall(tmp)
            for extracted in tmp.rglob("*"):
                if not extracted.is_file():
                    continue
                rel = extracted.relative_to(tmp)
                dest = base / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                os.replace(extracted, dest)

    unlinked = unlink_orphaned_custom_skills()
    return {
        "snapshot_id": safe_id,
        "restored_entries": len(names),
        "unlinked_skills": unlinked,
        "restored_at": now_iso(),
    }
