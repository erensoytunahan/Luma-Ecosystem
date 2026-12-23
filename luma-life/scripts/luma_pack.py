#!/usr/bin/env python3
"""Luma Pack — Shareable custom-skills/templates/rules packs with mandatory luma-gate wall.

Zero external dependencies (Python 3.9+ stdlib only).
Enforces Zip-Slip blocking, symlink blocking, SHA-256 verification, allowlisted paths,
and mandatory `luma_gate.scan_repo()` validation before export or import.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
import zipfile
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

MAX_PACK_FILES = 100
MAX_PACK_BYTES = 5 * 1024 * 1024
PACK_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")
ALLOWED_MEMBER_RE = re.compile(
    r"^(pack\.json|custom-skills/[a-z0-9][a-z0-9_-]{1,48}/SKILL\.md|"
    r"custom-templates/[a-z0-9][a-z0-9_-]{1,48}\.md|"
    r"custom-rules/[a-z0-9][a-z0-9_-]{1,48}\.md)$"
)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_HOME_PATH_RE = re.compile(r"(/Users/[A-Za-z0-9._-]+|/home/[A-Za-z0-9._-]+)")


def _validate_pack_name(name: str) -> str:
    clean = name.strip().lower()
    if not PACK_NAME_RE.match(clean):
        raise ValueError("Pack name must match ^[a-z0-9][a-z0-9-]{1,48}$.")
    return clean


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _has_pii(text: str) -> list[str]:
    hits: list[str] = []
    if _EMAIL_RE.search(text):
        hits.append("email_pattern")
    if _HOME_PATH_RE.search(text):
        hits.append("home_path_pattern")
    return hits


def _collect_custom_files(base: Path) -> list[tuple[str, Path]]:
    base_resolved = base.resolve()
    collected: list[tuple[str, Path]] = []

    skills_dir = base / "custom-skills"
    if skills_dir.is_dir() and not skills_dir.is_symlink():
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            if skill_md.is_symlink() or skill_md.parent.is_symlink():
                raise PermissionError(f"SYMLINK_ESCAPE_BLOCKED: {skill_md}")
            rel = skill_md.relative_to(base).as_posix()
            if ALLOWED_MEMBER_RE.match(rel) and base_resolved in skill_md.resolve().parents:
                collected.append((rel, skill_md))

    for folder in ("custom-templates", "custom-rules"):
        d = base / folder
        if d.is_dir() and not d.is_symlink():
            for md in sorted(d.glob("*.md")):
                if md.is_symlink():
                    raise PermissionError(f"SYMLINK_ESCAPE_BLOCKED: {md}")
                rel = md.relative_to(base).as_posix()
                if ALLOWED_MEMBER_RE.match(rel) and base_resolved in md.resolve().parents:
                    collected.append((rel, md))

    return collected


def export_pack(
    name: str,
    *,
    output_path: str = "",
    description: str = "",
) -> dict[str, Any]:
    """Export custom-skills, custom-templates, and custom-rules into a verified .luma-pack.zip."""
    pack_name = _validate_pack_name(name)
    base = luma_memory.state_dir()
    files = _collect_custom_files(base)
    if not files:
        return {
            "ok": False,
            "code": "EMPTY_PACK",
            "error": "No custom skills, templates, or rules found to export.",
        }

    with tempfile.TemporaryDirectory(prefix="luma_pack_exp_") as tmp:
        stage = Path(tmp)
        manifest_files: list[dict[str, str]] = []
        pii_hits: list[dict[str, Any]] = []
        total_bytes = 0

        for rel, src in files:
            raw = src.read_bytes()
            total_bytes += len(raw)
            if total_bytes > MAX_PACK_BYTES:
                return {"ok": False, "code": "PACK_TOO_LARGE", "error": "Pack exceeds 5 MB limit."}
            hits = _has_pii(raw.decode("utf-8", errors="ignore"))
            if hits:
                pii_hits.append({"file": rel, "reasons": hits})
            dst = stage / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(raw)
            manifest_files.append({"path": rel, "sha256": _sha256_bytes(raw)})

        desc_clean = description.strip()
        desc_pii = _has_pii(desc_clean)
        if desc_pii:
            pii_hits.append({"file": "pack.json:description", "reasons": desc_pii})

        if pii_hits:
            return {
                "ok": False,
                "code": "PACK_GATE_BLOCKED",
                "error": "PII pattern detected in pack files or description.",
                "pii_hits": pii_hits,
            }

        scan = luma_gate.scan_repo(stage)
        if not scan.get("passed") or int(scan.get("score", 0)) < 90:
            return {
                "ok": False,
                "code": "PACK_GATE_BLOCKED",
                "error": "luma-gate rejected exported pack.",
                "gate_score": int(scan.get("score", 0)),
                "findings": scan.get("findings", []),
            }

        manifest = {
            "name": pack_name,
            "version": "1.0.0",
            "description": description.strip(),
            "luma_min_version": "3.5.0",
            "created_at": dt.datetime.now().isoformat(timespec="seconds"),
            "files": manifest_files,
        }
        (stage / "pack.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

        if output_path.strip():
            out_file = Path(output_path).expanduser()
        else:
            packs_dir = base / "packs"
            packs_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            out_file = packs_dir / f"{pack_name}.luma-pack.zip"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(out_file, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(stage / "pack.json", arcname="pack.json")
            for rel, _ in files:
                zf.write(stage / rel, arcname=rel)

        return {
            "ok": True,
            "name": pack_name,
            "output_path": str(out_file),
            "file_count": len(manifest_files),
            "gate_score": int(scan.get("score", 0)),
            "manifest": manifest,
        }


def import_pack(zip_path: str, *, apply: bool = False) -> dict[str, Any]:
    """Validate and optionally install a .luma-pack.zip after Zip-Slip + luma-gate checks."""
    zp = Path(zip_path).expanduser()
    if not zp.is_file():
        return {"ok": False, "code": "PACK_NOT_FOUND", "error": f"Pack not found: {zp}"}

    base = luma_memory.state_dir()
    with tempfile.TemporaryDirectory(prefix="luma_pack_imp_") as tmp:
        stage = Path(tmp)
        total_uncompressed = 0
        extracted_rel: list[str] = []

        with zipfile.ZipFile(zp, "r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_PACK_FILES:
                return {"ok": False, "code": "PACK_TOO_MANY_FILES", "error": "Pack exceeds file count limit."}

            seen_names: set[str] = set()
            for info in infos:
                name = info.filename
                if name.endswith("/"):
                    continue
                if name in seen_names:
                    return {"ok": False, "code": "DUPLICATE_MEMBER", "error": f"Duplicate archive member: {name}"}
                seen_names.add(name)
                if name.startswith("/") or name.startswith("\\") or ".." in Path(name).parts:
                    return {"ok": False, "code": "ZIP_SLIP_BLOCKED", "error": f"Unsafe archive path: {name}"}
                mode = (info.external_attr >> 16) & 0o170000
                if mode == stat.S_IFLNK:
                    return {"ok": False, "code": "SYMLINK_BLOCKED", "error": f"Symlink in archive: {name}"}
                if not ALLOWED_MEMBER_RE.match(name):
                    return {"ok": False, "code": "DISALLOWED_PATH", "error": f"Disallowed pack member: {name}"}

                total_uncompressed += int(info.file_size)
                if total_uncompressed > MAX_PACK_BYTES:
                    return {"ok": False, "code": "PACK_TOO_LARGE", "error": "Pack exceeds 5 MB limit."}

                raw = zf.read(info)
                dst = stage / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(raw)
                if name != "pack.json":
                    extracted_rel.append(name)

        if not extracted_rel:
            return {"ok": False, "code": "EMPTY_PACK", "error": "No installable files found in pack."}

        manifest_path = stage / "pack.json"
        if not manifest_path.is_file():
            return {"ok": False, "code": "MISSING_MANIFEST", "error": "pack.json manifest is required."}
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {"ok": False, "code": "INVALID_MANIFEST", "error": "Corrupt pack.json manifest."}
        if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
            return {"ok": False, "code": "INVALID_MANIFEST", "error": "pack.json must declare a files list."}
        expected: dict[str, str] = {}
        for item in manifest["files"]:
            if not isinstance(item, dict) or "path" not in item or "sha256" not in item:
                return {"ok": False, "code": "INVALID_MANIFEST", "error": "Invalid manifest file entry."}
            expected[str(item["path"])] = str(item["sha256"])
        if set(extracted_rel) != set(expected.keys()):
            return {"ok": False, "code": "MANIFEST_MISMATCH", "error": "Archive members do not match pack.json manifest."}
        for rel in extracted_rel:
            actual = _sha256_bytes((stage / rel).read_bytes())
            if actual != expected[rel]:
                return {
                    "ok": False,
                    "code": "CHECKSUM_MISMATCH",
                    "error": f"SHA-256 mismatch for {rel}",
                }

        scan = luma_gate.scan_repo(stage)
        if not scan.get("passed") or int(scan.get("score", 0)) < 90:
            return {
                "ok": False,
                "code": "PACK_GATE_BLOCKED",
                "error": "luma-gate blocked imported pack.",
                "gate_score": int(scan.get("score", 0)),
                "findings": scan.get("findings", []),
            }

        if not apply:
            return {
                "ok": True,
                "mode": "dry-run",
                "manifest": manifest,
                "files": sorted(extracted_rel),
                "gate_score": int(scan.get("score", 0)),
            }

        snap = luma_evolve.create_snapshot("pre-pack-import")
        installed: list[str] = []
        base_resolved = base.resolve()
        for rel in sorted(extracted_rel):
            dst = base / rel
            if dst.exists() and dst.is_symlink():
                return {"ok": False, "code": "SYMLINK_ESCAPE_BLOCKED", "error": f"Symlink target blocked: {rel}"}
            dst.parent.mkdir(parents=True, exist_ok=True)
            if base_resolved not in dst.resolve().parents:
                return {"ok": False, "code": "SYMLINK_ESCAPE_BLOCKED", "error": f"Path escape blocked: {rel}"}
            raw = (stage / rel).read_bytes()
            fd, tmp_name = tempfile.mkstemp(prefix=".pack.", suffix=".tmp", dir=str(dst.parent))
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(raw)
                os.replace(tmp_name, dst)
            finally:
                if os.path.exists(tmp_name):
                    try:
                        os.unlink(tmp_name)
                    except OSError:
                        pass
            installed.append(rel)
            if rel.startswith("custom-skills/") and rel.endswith("/SKILL.md"):
                slug = Path(rel).parent.name
                try:
                    luma_evolve.link_custom_skill(slug, dst.parent)
                except Exception:
                    pass

        return {
            "ok": True,
            "mode": "apply",
            "manifest": manifest,
            "installed_files": installed,
            "snapshot_path": str(snap.get("path") or snap.get("snapshot_path") or ""),
            "gate_score": int(scan.get("score", 0)),
        }
