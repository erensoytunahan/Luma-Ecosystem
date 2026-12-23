#!/usr/bin/env python3
"""Luma MCP Server — Zero-dependency JSON-RPC 2.0 STDIO server (MCP 2024-11-05).

Exposes Luma's local-first memory (SQLite FTS5), bootstrap context, tasks, notes,
adaptive profile, read-only evolve preview, and static Luma Gate scanner natively
to Antigravity, Codex, Claude Code, Cursor, and Windsurf.

Protocol invariant: stdout carries ONLY single-line JSON-RPC messages.
All diagnostic logs go strictly to stderr.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

os.umask(0o077)

_SCRIPT_DIR = Path(__file__).resolve().parent
_BUILD_SCRIPTS = _SCRIPT_DIR.parent.parent / "luma-build" / "scripts"
for _p in (str(_SCRIPT_DIR), str(_BUILD_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import luma_editorial  # noqa: E402
import luma_evolve  # noqa: E402
import luma_friction  # noqa: E402
import luma_gate  # noqa: E402
import luma_memory  # noqa: E402
import luma_plans  # noqa: E402
import luma_profile  # noqa: E402
import luma_rd  # noqa: E402
import luma_vault  # noqa: E402
import luma_voice  # noqa: E402

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "luma-mcp", "version": "3.6.1"}

_EMAIL_RE = re.compile(r"[^\s@<>\"'(),;:/\\]{1,64}@[^\s@<>\"'(),;:/\\]{1,253}\.[^\s@<>\"'(),;:/\\.]{2,24}")
_HOME_PATH_RE = re.compile(r"(?:/Users/[^/\s\"']+|/home/[^/\s\"']+)")
_CRED_RE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{12,})\b")


def _redact_pii(obj: Any) -> Any:
    if isinstance(obj, str):
        out = _EMAIL_RE.sub("[REDACTED_EMAIL]", obj)
        out = _HOME_PATH_RE.sub("/Users/[REDACTED]", out)
        out = _CRED_RE.sub("[REDACTED_SECRET]", out)
        return out
    if isinstance(obj, list):
        return [_redact_pii(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _redact_pii(v) for k, v in obj.items()}
    return obj

TOOLS: list[dict[str, Any]] = [
    {
        "name": "luma_bootstrap",
        "description": "Single-call session resume returning profile, open tasks, overdue count, top memories, anti-loop fixes, latest gate receipt, and pending upgrade count. Pass since_revision for incremental sync.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string", "description": "Optional project filter."},
                "since_revision": {"type": "integer", "description": "Optional previous revision number."},
            },
        },
    },
    {
        "name": "luma_memory_store",
        "description": "Store an evidence-backed, searchable memory record (fact, decision, preference, lesson, project_context, anti_loop) in local SQLite FTS5.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "content": {"type": "string"},
                "kind": {"type": "string", "enum": list(luma_memory.VALID_KINDS)},
                "project": {"type": "string"},
                "tags": {"type": "string"},
                "importance": {"type": "integer", "minimum": 1, "maximum": 5},
                "source": {"type": "string"},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                "signature": {"type": "string"},
            },
            "required": ["title", "content"],
        },
    },
    {
        "name": "luma_memory_search",
        "description": "Search local memories using Turkish-aware FTS5 BM25 + exact symbol fallback (safe for C++, a-b, quotes).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "project": {"type": "string"},
                "kind": {"type": "string", "enum": list(luma_memory.VALID_KINDS)},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            },
        },
    },
    {
        "name": "luma_memory_archive",
        "description": "Reversibly archive (soft-delete) a memory record by ID.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer"}},
            "required": ["id"],
        },
    },
    {
        "name": "luma_task_manage",
        "description": "Manage local tasks (list, add, done, remove) scoped cleanly by project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["list", "add", "done", "remove"]},
                "project": {"type": "string"},
                "title": {"type": "string"},
                "due_date": {"type": "string"},
                "priority": {"type": "string", "enum": ["low", "normal", "high"]},
                "id": {"type": "integer"},
                "include_done": {"type": "boolean"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "luma_note_manage",
        "description": "Manage local notes (list, add, search, remove) scoped cleanly by project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["list", "add", "search", "remove"]},
                "project": {"type": "string"},
                "title": {"type": "string"},
                "body": {"type": "string"},
                "tag": {"type": "string"},
                "query": {"type": "string"},
                "id": {"type": "integer"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "luma_profile_get",
        "description": "Read the user's local adaptive profile (language, skill_level, domain, tone, currency, learned preferences, detected AI tools).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "luma_profile_learn",
        "description": "Record a concise user preference rule as data inside profile.json (never executable code).",
        "inputSchema": {
            "type": "object",
            "properties": {"rule": {"type": "string"}},
            "required": ["rule"],
        },
    },
    {
        "name": "luma_evolve_preview",
        "description": "Read-only analysis previewing tailored domain-pack or workflow upgrade candidates without modifying disk.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "luma_gate_scan",
        "description": "Run a 100% STATIC secret, safety, symlink-escape, and AI-slop scan on a directory. Never executes project code.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "staged": {"type": "boolean"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "luma_plan_manage",
        "description": "Create and manage profile-adapted personal plans (PRD, GDD, research_plan, story_brief, goal_plan, roadmap, or custom kind), custom sections, and milestones.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["create", "list", "show", "add_section", "add_milestone", "set_milestone_status", "milestone_to_task", "export_md"],
                },
                "id": {"type": "integer", "description": "Plan ID or milestone ID depending on action."},
                "title": {"type": "string"},
                "project": {"type": "string"},
                "kind": {"type": "string"},
                "summary": {"type": "string"},
                "heading": {"type": "string"},
                "content": {"type": "string"},
                "code": {"type": "string"},
                "deliverable": {"type": "string"},
                "due_date": {"type": "string"},
                "status": {"type": "string"},
                "with_defaults": {"type": "boolean"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "luma_handoff_manage",
        "description": "Save and retrieve structured session handoff notes (done, next_steps, blockers, decisions, touched_files) mirrored to the Obsidian vault.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["create", "latest", "list"]},
                "title": {"type": "string"},
                "project": {"type": "string"},
                "done_summary": {"type": "string"},
                "next_steps": {"type": "string"},
                "blockers": {"type": "string"},
                "decisions": {"type": "string"},
                "touched_files": {"type": "string"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "luma_vault_manage",
        "description": "Manage the Obsidian-compatible local Markdown vault (~/.luma-life/vault/) with [[WikiLinks]], #tags, backlinks, graph, and plan sync.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["add", "read", "list", "graph", "sync"]},
                "title": {"type": "string"},
                "body": {"type": "string"},
                "ref": {"type": "string"},
                "folder": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "project": {"type": "string"},
                "query": {"type": "string"},
                "tag": {"type": "string"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "luma_pulse_close",
        "description": "One-click session close: aggregates completed tasks, active plan progress, recent decisions/lessons, and latest gate receipt into a Handoff Note mirrored to the Obsidian vault and optionally syncs plans.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "title": {"type": "string"},
                "blockers": {"type": "string"},
                "next_steps": {"type": "string"},
                "sync_plans": {"type": "boolean"},
            },
        },
    },
    {
        "name": "luma_pulse_open",
        "description": "Morning/session-start launchpad returning latest handoff, top 3 open tasks (overdue first), next milestones, anti-loop warnings, and a compact quota-saving eco_prompt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
            },
        },
    },
    {
        "name": "luma_pulse_weekly",
        "description": "Run personalized weekly R&D based on profile + last 7 days of activity + recurring friction, writing vault/weekly/YYYY-Www.md and optionally auto-applying gate-verified custom upgrades.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "auto_apply_safe": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "luma_friction_log",
        "description": "Idempotently log a recurring friction event per (project, fingerprint, session_id). Seen in 2+ distinct sessions feeds weekly R&D automatically.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "fingerprint": {"type": "string"},
                "session_id": {"type": "string"},
                "tool": {"type": "string"},
                "summary": {"type": "string"},
                "minutes_lost": {"type": "integer", "minimum": 0},
            },
            "required": ["fingerprint", "session_id"],
        },
    },
    {
        "name": "luma_friction_candidates",
        "description": "List recurring friction fingerprints observed across 2+ independent sessions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "min_sessions": {"type": "integer", "minimum": 1},
            },
        },
    },
    {
        "name": "luma_editorial_check",
        "description": "Read-only anti-slop prose and citation linter (TR/EN). Accepts inline text only (never reads arbitrary host files) and returns score and line-numbered findings.",
        "inputSchema": {
            "type": "object",
            "required": ["text"],
            "properties": {
                "text": {"type": "string", "description": "Inline prose to inspect (max 512 KB)."},
                "mode": {"type": "string", "enum": ["general", "academic"]},
                "lang": {"type": "string", "enum": ["auto", "tr", "en"]},
                "voice_style": {"type": "string", "description": "Optional Voice DNA style to compare against (e.g. default, academic, work)."},
            },
        },
    },
    {
        "name": "luma_evolve_brief",
        "description": "Privacy-safe passive R&D brief summarizing recent topics, bottlenecks, recurring frictions, and installed custom skills (strictly excludes expenses).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "minimum": 1, "maximum": 90},
                "project": {"type": "string"},
            },
        },
    },
    {
        "name": "luma_evolve_propose",
        "description": "Stage a tailored skill, template, or rule proposal into the pending Upgrade Inbox after PII, size, and luma-gate verification. Never auto-applies.",
        "inputSchema": {
            "type": "object",
            "required": ["title", "domain", "kind", "summary", "body"],
            "properties": {
                "title": {"type": "string"},
                "domain": {"type": "string"},
                "kind": {"type": "string", "enum": ["skill", "template", "rule"]},
                "summary": {"type": "string"},
                "body": {"type": "string"},
                "rationale": {"type": "string"},
                "slug": {"type": "string"},
            },
        },
    },
    {
        "name": "luma_evolve_review",
        "description": "Review applied custom upgrades against age and recurring friction to recommend keep, revise_or_rollback, prune_or_reapply, or wait.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "min_age_days": {"type": "integer", "minimum": 0},
            },
        },
    },
    {
        "name": "luma_voice_card",
        "description": "Return a compact, local Voice DNA style card (metrics + personal rules, zero raw sample text) so writing stays in the user's own voice.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "style": {"type": "string", "description": "Context style name (default: 'default')."},
            },
        },
    },
    {
        "name": "luma_voice_manage",
        "description": "Manage local Voice DNA profiles directly from MCP: card, learn (inline sample text, zero raw text stored), rule_add, or list.",
        "inputSchema": {
            "type": "object",
            "required": ["action"],
            "properties": {
                "action": {"type": "string", "enum": ["card", "learn", "rule_add", "list"]},
                "style": {"type": "string", "description": "Context style name (default: 'default')."},
                "text": {"type": "string", "description": "Inline writing sample (for action='learn')."},
                "rule": {"type": "string", "description": "Single-line personal style rule (for action='rule_add')."},
                "lang": {"type": "string", "enum": ["auto", "tr", "en"]},
            },
        },
    },
    {
        "name": "luma_friction_resolve",
        "description": "Mark a recurring friction fingerprint as resolved with a decision and review window (days).",
        "inputSchema": {
            "type": "object",
            "required": ["fingerprint", "decision"],
            "properties": {
                "project": {"type": "string"},
                "fingerprint": {"type": "string"},
                "decision": {"type": "string"},
                "review_days": {"type": "integer", "minimum": 1},
            },
        },
    },
]

RESOURCES: list[dict[str, Any]] = [
    {
        "uri": "luma://profile",
        "name": "Luma User Profile",
        "description": "Current local adaptive profile JSON.",
        "mimeType": "application/json",
    },
    {
        "uri": "luma://bootstrap",
        "name": "Luma Bootstrap Context",
        "description": "Current single-call session resume snapshot JSON.",
        "mimeType": "application/json",
    },
    {
        "uri": "luma://vault/graph",
        "name": "Luma Knowledge Graph",
        "description": "Obsidian-compatible [[WikiLinks]] graph nodes and edges.",
        "mimeType": "application/json",
    },
]


def _log(msg: str) -> None:
    print(f"[luma-mcp] {msg}", file=sys.stderr, flush=True)


def _ok_tool(payload: Any) -> dict[str, Any]:
    safe = _redact_pii(payload)
    return {
        "content": [{"type": "text", "text": json.dumps(safe, ensure_ascii=False)}],
        "isError": False,
    }


def _err_tool(message: str) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": str(_redact_pii(str(message)))}],
        "isError": True,
    }


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(args, dict):
        return _err_tool("Tool arguments must be a JSON object.")

    try:
        if name == "luma_bootstrap":
            pending = len(luma_evolve.list_inbox(status="pending"))
            res = luma_memory.bootstrap_context(
                project=str(args.get("project", "")),
                since_revision=args.get("since_revision"),
                profile=luma_profile.load_profile(),
                pending_upgrades_count=pending,
            )
            return _ok_tool(res)

        if name == "luma_memory_store":
            res = luma_memory.store_memory(
                title=str(args["title"]),
                content=str(args["content"]),
                kind=str(args.get("kind", "fact")),
                project=str(args.get("project", "")),
                tags=str(args.get("tags", "")),
                importance=int(args.get("importance", 3)),
                source=str(args.get("source", "mcp")),
                confidence=float(args.get("confidence", 1.0)),
                signature=str(args.get("signature", "")),
            )
            return _ok_tool(res)

        if name == "luma_memory_search":
            res = luma_memory.search_memories(
                str(args.get("query", "")),
                project=str(args.get("project", "")),
                kind=str(args.get("kind", "")),
                limit=int(args.get("limit", 15)),
            )
            return _ok_tool(res)

        if name == "luma_memory_archive":
            return _ok_tool(luma_memory.archive_memory(int(args["id"])))

        if name == "luma_task_manage":
            action = str(args.get("action", "")).lower()
            proj = str(args.get("project", "")).strip()
            conn = luma_memory.get_conn()
            try:
                if action == "list":
                    clauses = []
                    params: list[Any] = []
                    if not args.get("include_done"):
                        clauses.append("done = 0")
                    if proj:
                        clauses.append("project = ?")
                        params.append(proj)
                    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
                    rows = [
                        dict(r)
                        for r in conn.execute(
                            f"SELECT id, title, due_date, priority, done, project FROM tasks {where} ORDER BY done ASC, id DESC LIMIT 50",
                            params,
                        ).fetchall()
                    ]
                    return _ok_tool({"tasks": rows})
                if action == "add":
                    title = str(args.get("title", "")).strip()
                    if not title:
                        return _err_tool("Task title cannot be empty.")
                    prio = str(args.get("priority", "normal"))
                    if prio not in luma_memory.VALID_PRIORITIES:
                        prio = "normal"
                    cur = conn.execute(
                        "INSERT INTO tasks (title, due_date, priority, created_at, project) VALUES (?, ?, ?, ?, ?)",
                        (title, str(args.get("due_date", "")), prio, luma_memory.now_iso(), proj),
                    )
                    conn.commit()
                    return _ok_tool({"ok": True, "id": int(cur.lastrowid)})
                if action == "done":
                    cur = conn.execute(
                        "UPDATE tasks SET done = 1, completed_at = ? WHERE id = ?",
                        (luma_memory.now_iso(), int(args["id"])),
                    )
                    conn.commit()
                    return _ok_tool({"ok": cur.rowcount > 0, "id": int(args["id"])})
                if action == "remove":
                    cur = conn.execute("DELETE FROM tasks WHERE id = ?", (int(args["id"]),))
                    conn.commit()
                    return _ok_tool({"ok": cur.rowcount > 0, "id": int(args["id"])})
                return _err_tool(f"Unknown task action: {action}")
            finally:
                conn.close()

        if name == "luma_note_manage":
            action = str(args.get("action", "")).lower()
            proj = str(args.get("project", "")).strip()
            conn = luma_memory.get_conn()
            try:
                if action == "list":
                    if proj:
                        rows = [
                            dict(r)
                            for r in conn.execute(
                                "SELECT id, title, body, tag, project, created_at FROM notes WHERE project = ? ORDER BY id DESC LIMIT 30",
                                (proj,),
                            ).fetchall()
                        ]
                    else:
                        rows = [
                            dict(r)
                            for r in conn.execute(
                                "SELECT id, title, body, tag, project, created_at FROM notes ORDER BY id DESC LIMIT 30"
                            ).fetchall()
                        ]
                    return _ok_tool({"notes": rows})
                if action == "add":
                    title = str(args.get("title", "")).strip()
                    if not title:
                        return _err_tool("Note title cannot be empty.")
                    cur = conn.execute(
                        "INSERT INTO notes (title, body, tag, created_at, project) VALUES (?, ?, ?, ?, ?)",
                        (title, str(args.get("body", "")), str(args.get("tag", "genel")) or "genel", luma_memory.now_iso(), proj),
                    )
                    conn.commit()
                    return _ok_tool({"ok": True, "id": int(cur.lastrowid)})
                if action == "search":
                    q = str(args.get("query", "")).strip()
                    res = luma_memory.search_all(q, project=proj, limit=20)
                    return _ok_tool({"notes": res["notes"]})
                if action == "remove":
                    cur = conn.execute("DELETE FROM notes WHERE id = ?", (int(args["id"]),))
                    conn.commit()
                    return _ok_tool({"ok": cur.rowcount > 0, "id": int(args["id"])})
                return _err_tool(f"Unknown note action: {action}")
            finally:
                conn.close()

        if name == "luma_profile_get":
            return _ok_tool(luma_profile.load_profile())

        if name == "luma_profile_learn":
            return _ok_tool(luma_profile.add_learned_preference(str(args["rule"])))

        if name == "luma_evolve_preview":
            candidates = luma_evolve.preview_upgrades(luma_profile.load_profile(), luma_memory.db_path())
            return _ok_tool({"candidates": candidates, "note": "Read-only preview. Apply via CLI or Luma App."})

        if name == "luma_gate_scan":
            res = luma_gate.scan_repo(Path(str(args["path"])), staged_only=bool(args.get("staged", False)))
            return _ok_tool(res)

        if name == "luma_plan_manage":
            action = str(args.get("action", "")).lower()
            if action == "create":
                return _ok_tool(
                    luma_plans.create_plan(
                        title=str(args["title"]),
                        project=str(args.get("project", "")),
                        kind=str(args.get("kind", "")),
                        summary=str(args.get("summary", "")),
                        profile=luma_profile.load_profile(),
                        with_defaults=bool(args.get("with_defaults", True)),
                    )
                )
            if action == "list":
                return _ok_tool({"plans": luma_plans.list_plans(project=str(args.get("project", "")), status=str(args.get("status", "")))})
            if action == "show":
                return _ok_tool(luma_plans.get_plan(int(args["id"])))
            if action == "add_section":
                return _ok_tool(luma_plans.set_custom_section(int(args["id"]), str(args["heading"]), str(args.get("content", ""))))
            if action == "add_milestone":
                return _ok_tool(
                    luma_plans.add_milestone(
                        int(args["id"]),
                        str(args["title"]),
                        code=str(args.get("code", "")),
                        deliverable=str(args.get("deliverable", "")),
                        due_date=str(args.get("due_date", "")),
                    )
                )
            if action == "set_milestone_status":
                return _ok_tool(luma_plans.set_milestone_status(int(args["id"]), str(args["status"])))
            if action == "milestone_to_task":
                return _ok_tool(luma_plans.milestone_to_task(int(args["id"])))
            if action == "export_md":
                return _ok_tool({"markdown": luma_plans.render_plan_markdown(int(args["id"]))})
            return _err_tool(f"Unknown plan action: {action}")

        if name == "luma_handoff_manage":
            action = str(args.get("action", "")).lower()
            if action == "create":
                return _ok_tool(
                    luma_vault.create_handoff(
                        title=str(args["title"]),
                        project=str(args.get("project", "")),
                        done_summary=str(args.get("done_summary", "")),
                        next_steps=str(args.get("next_steps", "")),
                        blockers=str(args.get("blockers", "")),
                        decisions=str(args.get("decisions", "")),
                        touched_files=str(args.get("touched_files", "")),
                    )
                )
            if action == "latest":
                return _ok_tool({"handoff": luma_vault.latest_handoff(str(args.get("project", "")))})
            if action == "list":
                return _ok_tool({"handoffs": luma_vault.list_handoffs(project=str(args.get("project", "")))})
            return _err_tool(f"Unknown handoff action: {action}")

        if name == "luma_vault_manage":
            action = str(args.get("action", "")).lower()
            if action == "add":
                return _ok_tool(
                    luma_vault.upsert_vault_note(
                        title=str(args["title"]),
                        body=str(args.get("body", "")),
                        folder=str(args.get("folder", "")),
                        tags=[str(t) for t in (args.get("tags") or [])],
                        project=str(args.get("project", "")),
                    )
                )
            if action == "read":
                return _ok_tool(luma_vault.read_vault_note(str(args["ref"])))
            if action == "list":
                return _ok_tool({"notes": luma_vault.list_vault_notes(query=str(args.get("query", "")), tag=str(args.get("tag", "")))})
            if action == "graph":
                return _ok_tool(luma_vault.build_graph())
            if action == "sync":
                return _ok_tool(luma_vault.sync_plans_to_vault())
            return _err_tool(f"Unknown vault action: {action}")

        if name == "luma_pulse_close":
            return _ok_tool(
                luma_vault.pulse_close(
                    project=str(args.get("project", "")),
                    title=str(args.get("title", "")),
                    blockers=str(args.get("blockers", "")),
                    next_steps=str(args.get("next_steps", "")),
                    sync_plans=bool(args.get("sync_plans", True)),
                )
            )

        if name == "luma_pulse_open":
            return _ok_tool(
                luma_vault.pulse_open(
                    project=str(args.get("project", "")),
                    profile=luma_profile.load_profile(),
                )
            )

        if name == "luma_pulse_weekly":
            return _ok_tool(
                luma_friction.weekly_rd(
                    project=str(args.get("project", "")),
                    auto_apply_safe=args.get("auto_apply_safe") is True,
                )
            )

        if name == "luma_friction_log":
            return _ok_tool(
                luma_friction.log_friction(
                    project=str(args.get("project", "")),
                    fingerprint=str(args["fingerprint"]),
                    session_id=str(args["session_id"]),
                    tool=str(args.get("tool", "luma")),
                    summary=str(args.get("summary", "")),
                    minutes_lost=int(args.get("minutes_lost", 0)),
                )
            )

        if name == "luma_friction_candidates":
            return _ok_tool(
                {
                    "candidates": luma_friction.list_candidates(
                        project=str(args.get("project", "")),
                        min_sessions=int(args.get("min_sessions", 2)),
                    )
                }
            )

        if name == "luma_editorial_check":
            if "text" not in args or not isinstance(args.get("text"), str):
                return _err_tool("Provide inline 'text' string to inspect (MCP tool does not read host files).")
            mode = str(args.get("mode") or "general")
            lang = str(args.get("lang") or "auto")
            voice_style = str(args.get("voice_style") or "")
            res = luma_editorial.analyze_text(args["text"], mode=mode, lang=lang, voice_style=voice_style)
            return _ok_tool(res)

        if name == "luma_evolve_brief":
            return _ok_tool(
                luma_rd.build_evolve_brief(
                    days=int(args.get("days", 14)),
                    project=str(args.get("project", "")),
                )
            )

        if name == "luma_evolve_propose":
            return _ok_tool(
                luma_rd.stage_verified_proposal(
                    title=str(args["title"]),
                    domain=str(args["domain"]),
                    kind=str(args["kind"]),
                    summary=str(args["summary"]),
                    body=str(args["body"]),
                    rationale=str(args.get("rationale", "")),
                    slug=str(args.get("slug", "")),
                )
            )

        if name == "luma_evolve_review":
            return _ok_tool(
                luma_rd.review_applied_upgrades(min_age_days=int(args.get("min_age_days", 14)))
            )

        if name == "luma_voice_card":
            return _ok_tool(luma_voice.build_voice_card(str(args.get("style") or "default")))

        if name == "luma_voice_manage":
            action = str(args.get("action") or "").strip().lower()
            style = str(args.get("style") or "default")
            if action == "card":
                return _ok_tool(luma_voice.build_voice_card(style))
            if action == "list":
                return _ok_tool({"ok": True, "styles": luma_voice.list_styles()})
            if action == "learn":
                if "text" not in args or not isinstance(args.get("text"), str):
                    return _err_tool("Provide inline 'text' string for action='learn'.")
                return _ok_tool(
                    luma_voice.learn_from_texts(
                        [args["text"]],
                        style=style,
                        lang=str(args.get("lang") or "auto"),
                    )
                )
            if action == "rule_add":
                if "rule" not in args or not isinstance(args.get("rule"), str):
                    return _err_tool("Provide single-line 'rule' string for action='rule_add'.")
                return _ok_tool(luma_voice.add_rule(args["rule"], style=style))
            return _err_tool(f"Unknown voice action: {action}")

        if name == "luma_friction_resolve":
            return _ok_tool(
                luma_friction.resolve_friction(
                    project=str(args.get("project", "")),
                    fingerprint=str(args["fingerprint"]),
                    decision=str(args["decision"]),
                    review_days=int(args.get("review_days", 14)),
                )
            )

        return _err_tool(f"Unknown tool: {name}")
    except (KeyError, ValueError, TypeError) as exc:
        return _err_tool(str(exc))


def handle_request(req: Any) -> dict[str, Any] | None:
    if not isinstance(req, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}

    has_id = "id" in req
    req_id = req.get("id")
    method = req.get("method")

    if not isinstance(method, str) or not method:
        if not has_id:
            return None
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32600, "message": "Invalid Request"}}

    # Notifications (no id field) must NEVER receive a response
    if not has_id:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": SERVER_INFO,
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        params = req.get("params") or {}
        if not isinstance(params, dict) or not isinstance(params.get("name"), str):
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "Invalid params"}}
        result = _call_tool(params["name"], params.get("arguments") or {})
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": RESOURCES}}

    if method == "resources/read":
        params = req.get("params") or {}
        uri = str(params.get("uri", ""))
        if uri == "luma://profile":
            text = json.dumps(_redact_pii(luma_profile.load_profile()), ensure_ascii=False)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": text}]}}
        if uri == "luma://bootstrap":
            pending = len(luma_evolve.list_inbox(status="pending"))
            text = json.dumps(
                _redact_pii(
                    luma_memory.bootstrap_context(
                        profile=luma_profile.load_profile(),
                        pending_upgrades_count=pending,
                    )
                ),
                ensure_ascii=False,
            )
            return {"jsonrpc": "2.0", "id": req_id, "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": text}]}}
        if uri == "luma://vault/graph":
            text = json.dumps(_redact_pii(luma_vault.build_graph()), ensure_ascii=False)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": text}]}}
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32002, "message": f"Resource not found: {uri}"}}

    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    # Ensure UTF-8 stdio framing across platforms
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass

    _log("Starting Luma STDIO MCP server v3.6.1")
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
            sys.stdout.write(json.dumps(err, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
