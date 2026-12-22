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

    proposal["status"] = "applied"
    proposal["applied_at"] = now_iso()
    proposal["snapshot_id"] = snapshot["id"]
    proposal["target_path"] = str(dest)
    _atomic_write_text(_proposal_path(proposal_id), json.dumps(proposal, indent=2, ensure_ascii=False) + "\n")
    return {"proposal": proposal, "snapshot": snapshot, "target": str(dest)}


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

    return {"snapshot_id": safe_id, "restored_entries": len(names), "restored_at": now_iso()}
