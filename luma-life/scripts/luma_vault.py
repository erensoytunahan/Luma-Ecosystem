#!/usr/bin/env python3
"""Luma Vault & Handoffs — Session handoff notes + Obsidian-compatible Markdown knowledge vault.

Zero external dependencies (Python 3.9+ stdlib only).
Open `<LUMA_LIFE_HOME>/vault/` directly in Obsidian to browse YAML frontmatter,
`[[WikiLinks]]`, `#tags`, backlinks, synced plans/PRDs, and session handoffs.
"""

from __future__ import annotations

import datetime as dt
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import luma_memory  # noqa: E402
import luma_plans  # noqa: E402

WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")
TAG_RE = re.compile(r"(?:^|\s)#([a-zA-Z0-9_/-]{2,40})")
SAFE_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
SAFE_FOLDER_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


def vault_dir() -> Path:
    path = luma_memory.state_dir() / "vault"
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path


def slugify(text: str) -> str:
    norm = luma_memory.normalize_search_text(text)
    cleaned = re.sub(r"[^a-z0-9]+", "-", norm).strip("-")
    if not cleaned:
        return "note"
    return cleaned[:60].strip("-")


def validate_note_slug(slug: str) -> str:
    s = slug.strip().lower()
    if s.endswith(".md"):
        s = s[:-3]
    if not SAFE_SLUG_RE.match(s):
        raise ValueError(f"Invalid note slug '{slug}'.")
    return s


def _validate_folder(folder: str) -> str:
    f = folder.strip().lower().strip("/")
    if not f:
        return ""
    if not SAFE_FOLDER_RE.match(f):
        raise ValueError(f"Invalid vault folder '{folder}'.")
    return f


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".vault.", suffix=".tmp", dir=str(path.parent))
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


def _parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    raw_fm = text[4:end]
    body = text[end + 5 :]
    meta: dict[str, Any] = {}
    for line in raw_fm.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        key = k.strip().lower()
        val = v.strip()
        if val.startswith("[") and val.endswith("]"):
            meta[key] = [x.strip().strip('"').strip("'") for x in val[1:-1].split(",") if x.strip()]
        else:
            meta[key] = val.strip('"').strip("'")
    return meta, body


def _extract_links(text: str) -> list[str]:
    seen: list[str] = []
    for m in WIKILINK_RE.finditer(text):
        target = m.group(1).strip()
        if target and target not in seen:
            seen.append(target)
    return seen


def _extract_tags(meta: dict[str, Any], body: str) -> list[str]:
    tags: list[str] = []
    fm_tags = meta.get("tags")
    if isinstance(fm_tags, list):
        tags.extend(str(t).lstrip("#").strip() for t in fm_tags if str(t).strip())
    elif isinstance(fm_tags, str) and fm_tags.strip():
        tags.extend(t.strip().lstrip("#") for t in fm_tags.split(",") if t.strip())
    for m in TAG_RE.finditer(body):
        t = m.group(1).strip()
        if t and t not in tags:
            tags.append(t)
    return sorted(set(tags))


def upsert_vault_note(
    *,
    title: str,
    body: str,
    folder: str = "",
    tags: list[str] | None = None,
    project: str = "",
    slug: str = "",
) -> dict[str, Any]:
    title_clean = title.strip()
    if not title_clean:
        raise ValueError("Vault note title cannot be empty.")
    safe_folder = _validate_folder(folder)
    safe_slug = validate_note_slug(slug if slug else slugify(title_clean))
    base = vault_dir()
    target = (base / safe_folder / f"{safe_slug}.md") if safe_folder else (base / f"{safe_slug}.md")
    if base.resolve() not in target.resolve().parents:
        raise ValueError("Vault path escape blocked.")

    clean_tags = sorted({t.strip().lstrip("#") for t in (tags or []) if t.strip()})
    ts = luma_memory.now_iso()
    fm_lines = [
        "---",
        f'title: "{title_clean.replace(chr(34), chr(39))}"',
        f'project: "{project.strip()}"',
        f"tags: [{', '.join(clean_tags)}]",
        f"updated_at: {ts}",
        "---",
        "",
    ]
    content = "\n".join(fm_lines) + body.strip() + "\n"
    _atomic_write(target, content)
    rel_path = str(target.relative_to(base)).replace("\\", "/")
    return {
        "slug": safe_slug,
        "rel_path": rel_path,
        "folder": safe_folder,
        "title": title_clean,
        "project": project.strip(),
        "tags": clean_tags,
        "links": _extract_links(body),
        "updated_at": ts,
    }


def _scan_all_vault_files() -> list[dict[str, Any]]:
    base = vault_dir()
    items: list[dict[str, Any]] = []
    for p in sorted(base.rglob("*.md")):
        if p.is_symlink() or not p.is_file():
            continue
        try:
            rel = str(p.relative_to(base)).replace("\\", "/")
            raw = p.read_text(encoding="utf-8")
        except OSError:
            continue
        meta, body = _parse_frontmatter(raw)
        slug = p.stem.lower()
        folder = str(p.parent.relative_to(base)).replace("\\", "/") if p.parent != base else ""
        title = str(meta.get("title") or p.stem)
        items.append({
            "slug": slug,
            "rel_path": rel,
            "folder": folder,
            "title": title,
            "project": str(meta.get("project", "")),
            "tags": _extract_tags(meta, body),
            "links": _extract_links(body),
            "updated_at": str(meta.get("updated_at", "")),
            "body": body.strip(),
        })
    return items


def _resolve_link_to_slug(link_text: str, notes: list[dict[str, Any]]) -> str:
    norm_slug = slugify(link_text)
    low = link_text.strip().lower()
    for n in notes:
        if n["slug"] == low or n["slug"] == norm_slug or n["title"].lower() == low:
            return n["slug"]
    return norm_slug


def list_vault_notes(*, query: str = "", tag: str = "") -> list[dict[str, Any]]:
    notes = _scan_all_vault_files()
    backlink_counts: dict[str, int] = {n["slug"]: 0 for n in notes}
    for src in notes:
        for link in src["links"]:
            tgt = _resolve_link_to_slug(link, notes)
            if tgt in backlink_counts and tgt != src["slug"]:
                backlink_counts[tgt] += 1

    q_norm = luma_memory.normalize_search_text(query) if query.strip() else ""
    t_norm = tag.strip().lstrip("#").lower()
    out: list[dict[str, Any]] = []
    for n in notes:
        if t_norm and t_norm not in {x.lower() for x in n["tags"]}:
            continue
        if q_norm and q_norm not in luma_memory.normalize_search_text(f"{n['title']} {n['body']}"):
            continue
        out.append({
            "slug": n["slug"],
            "rel_path": n["rel_path"],
            "folder": n["folder"],
            "title": n["title"],
            "project": n["project"],
            "tags": n["tags"],
            "links": n["links"],
            "backlink_count": backlink_counts.get(n["slug"], 0),
            "updated_at": n["updated_at"],
        })
    return out


def read_vault_note(slug_or_rel: str) -> dict[str, Any]:
    raw_ref = slug_or_rel.strip().replace("\\", "/")
    if ".." in Path(raw_ref).parts or raw_ref.startswith("/"):
        raise ValueError(f"Invalid vault note reference: {slug_or_rel}")
    target_slug = Path(raw_ref).stem.lower()
    notes = _scan_all_vault_files()
    found = next((n for n in notes if n["rel_path"].lower() == raw_ref.lower() or n["slug"] == target_slug), None)
    if not found:
        raise ValueError(f"Vault note not found: {slug_or_rel}")

    backlinks: list[dict[str, str]] = []
    for src in notes:
        if src["slug"] == found["slug"]:
            continue
        for link in src["links"]:
            if _resolve_link_to_slug(link, notes) == found["slug"]:
                backlinks.append({"slug": src["slug"], "title": src["title"], "rel_path": src["rel_path"]})
                break

    return {**found, "backlinks": backlinks}


def build_graph() -> dict[str, Any]:
    notes = _scan_all_vault_files()
    nodes_map: dict[str, dict[str, Any]] = {}
    for n in notes:
        nodes_map[n["slug"]] = {
            "id": n["slug"],
            "title": n["title"],
            "folder": n["folder"],
            "degree": 0,
            "exists": True,
        }

    edges: list[dict[str, str]] = []
    seen_edges: set[tuple[str, str]] = set()
    for src in notes:
        for link in src["links"]:
            tgt = _resolve_link_to_slug(link, notes)
            if tgt == src["slug"]:
                continue
            if tgt not in nodes_map:
                nodes_map[tgt] = {
                    "id": tgt,
                    "title": link.strip(),
                    "folder": "",
                    "degree": 0,
                    "exists": False,
                }
            pair = (src["slug"], tgt)
            if pair not in seen_edges:
                seen_edges.add(pair)
                edges.append({"source": src["slug"], "target": tgt})
                nodes_map[src["slug"]]["degree"] += 1
                nodes_map[tgt]["degree"] += 1

    return {"nodes": list(nodes_map.values()), "edges": edges}


def create_handoff(
    *,
    title: str,
    project: str = "",
    done_summary: str = "",
    next_steps: str = "",
    blockers: str = "",
    decisions: str = "",
    touched_files: str = "",
    write_to_vault: bool = True,
) -> dict[str, Any]:
    title_clean = title.strip()
    if not title_clean:
        raise ValueError("Handoff title cannot be empty.")
    proj = project.strip()
    ts = luma_memory.now_iso()
    conn = luma_memory.get_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO handoffs (
                project, title, done_summary, next_steps, blockers, decisions, touched_files, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                proj,
                title_clean,
                done_summary.strip(),
                next_steps.strip(),
                blockers.strip(),
                decisions.strip(),
                touched_files.strip(),
                ts,
            ),
        )
        hid = int(cur.lastrowid)
        luma_memory._bump_revision(conn)
        conn.commit()
        row = dict(conn.execute("SELECT * FROM handoffs WHERE id = ?", (hid,)).fetchone())
    finally:
        conn.close()

    vault_note = None
    if write_to_vault:
        today = dt.date.today().isoformat()
        proj_link = f"[[{proj}]]" if proj else "— "
        body = (
            f"# {title_clean}\n\n"
            f"- **Project:** {proj_link}\n"
            f"- **Date:** {ts}\n\n"
            f"## Done\n{done_summary.strip() or '—'}\n\n"
            f"## Next Steps\n{next_steps.strip() or '—'}\n\n"
            f"## Blockers\n{blockers.strip() or 'None'}\n\n"
            f"## Decisions\n{decisions.strip() or '—'}\n\n"
            f"## Touched Files\n{touched_files.strip() or '—'}\n"
        )
        vault_note = upsert_vault_note(
            title=title_clean,
            body=body,
            folder="handoffs",
            tags=["handoff", *([slugify(proj)] if proj else [])],
            project=proj,
            slug=f"{today}-{slugify(title_clean)}-{hid}",
        )
    return {"handoff": row, "vault_note": vault_note}


def latest_handoff(project: str = "") -> dict[str, Any] | None:
    proj = project.strip()
    conn = luma_memory.get_conn()
    try:
        if proj:
            row = conn.execute("SELECT * FROM handoffs WHERE project = ? ORDER BY id DESC LIMIT 1", (proj,)).fetchone()
        else:
            row = conn.execute("SELECT * FROM handoffs ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_handoffs(*, project: str = "", limit: int = 15) -> list[dict[str, Any]]:
    proj = project.strip()
    lim = max(1, min(100, int(limit)))
    conn = luma_memory.get_conn()
    try:
        if proj:
            rows = conn.execute("SELECT * FROM handoffs WHERE project = ? ORDER BY id DESC LIMIT ?", (proj, lim)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM handoffs ORDER BY id DESC LIMIT ?", (lim,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def sync_plans_to_vault() -> dict[str, Any]:
    plans = luma_plans.list_plans(limit=100)
    synced: list[str] = []
    for p in plans:
        md = luma_plans.render_plan_markdown(int(p["id"]))
        if p.get("project"):
            md = f"Related: [[{p['project']}]]\n\n" + md
        note = upsert_vault_note(
            title=str(p["title"]),
            body=md,
            folder="plans",
            tags=["plan", str(p["kind"])],
            project=str(p.get("project", "")),
            slug=f"plan-{p['id']}-{slugify(str(p['title']))}",
        )
        synced.append(note["rel_path"])
    return {"synced_count": len(synced), "files": synced, "vault_path": str(vault_dir())}


def pulse_close(
    *,
    project: str = "",
    title: str = "",
    blockers: str = "",
    next_steps: str = "",
    sync_plans: bool = True,
) -> dict[str, Any]:
    """One-click session close: aggregate tasks, plans, memories & gate receipt into a Handoff + Vault note."""
    proj = project.strip()
    today = dt.date.today().isoformat()

    conn = luma_memory.get_conn()
    try:
        if proj:
            done_rows = conn.execute(
                "SELECT id, title, completed_at FROM tasks WHERE done = 1 AND project = ? AND completed_at >= ? ORDER BY completed_at DESC LIMIT 10",
                (proj, today),
            ).fetchall()
            if not done_rows:
                done_rows = conn.execute(
                    "SELECT id, title, completed_at FROM tasks WHERE done = 1 AND project = ? ORDER BY completed_at DESC, id DESC LIMIT 5",
                    (proj,),
                ).fetchall()
            mem_rows = conn.execute(
                """
                SELECT kind, title, content FROM memories
                WHERE archived = 0 AND project = ? AND kind IN ('decision', 'lesson', 'anti_loop')
                ORDER BY id DESC LIMIT 5
                """,
                (proj,),
            ).fetchall()
        else:
            done_rows = conn.execute(
                "SELECT id, title, completed_at FROM tasks WHERE done = 1 AND completed_at >= ? ORDER BY completed_at DESC LIMIT 10",
                (today,),
            ).fetchall()
            if not done_rows:
                done_rows = conn.execute(
                    "SELECT id, title, completed_at FROM tasks WHERE done = 1 ORDER BY completed_at DESC, id DESC LIMIT 5"
                ).fetchall()
            mem_rows = conn.execute(
                """
                SELECT kind, title, content FROM memories
                WHERE archived = 0 AND kind IN ('decision', 'lesson', 'anti_loop')
                ORDER BY id DESC LIMIT 5
                """
            ).fetchall()
    finally:
        conn.close()

    active_plans = luma_plans.list_plans(project=proj, status="active", limit=5)
    gate = luma_memory.latest_gate_receipt(proj)

    done_lines: list[str] = []
    if done_rows:
        for r in done_rows:
            done_lines.append(f"- [x] #{r['id']} {r['title']}")
    else:
        done_lines.append("- No completed tasks recorded in this pulse.")

    next_lines: list[str] = []
    if next_steps.strip():
        next_lines.append(next_steps.strip())
    for p in active_plans:
        prog = p.get("progress") or {"done": 0, "total": 0}
        done_lines.append(f"- Plan: [[{p['title']}]] ({prog['done']}/{prog['total']})")
        for m in p.get("milestones") or []:
            if m.get("status") in ("in_progress", "pending"):
                next_lines.append(f"- {m.get('code', 'M?')} {m.get('title', '')} ({m.get('status')}) — {p['title']}")
                break

    dec_lines: list[str] = []
    for m in mem_rows:
        dec_lines.append(f"- [{m['kind']}] {m['title']}: {str(m['content'])[:120]}")
    if gate:
        verdict = gate.get("verdict", "UNKNOWN")
        score = gate.get("score", 0)
        dec_lines.append(f"- [gate] {verdict} (score={score}/100)")

    final_title = title.strip() or f"Session Pulse — {proj or 'workspace'} ({today})"
    res = create_handoff(
        title=final_title,
        project=proj,
        done_summary="\n".join(done_lines),
        next_steps="\n".join(next_lines) or "—",
        blockers=blockers.strip(),
        decisions="\n".join(dec_lines) or "—",
        write_to_vault=True,
    )
    synced = sync_plans_to_vault() if sync_plans else {"synced_count": 0, "files": [], "vault_path": str(vault_dir())}
    return {
        "handoff": res["handoff"],
        "vault_note": res["vault_note"],
        "synced_plans": synced,
        "summary_counts": {
            "completed_tasks": len(done_rows),
            "active_plans": len(active_plans),
            "recent_memories": len(mem_rows),
            "has_gate_receipt": bool(gate),
        },
    }
