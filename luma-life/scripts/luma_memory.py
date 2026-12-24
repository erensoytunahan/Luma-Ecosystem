#!/usr/bin/env python3
"""Luma Memory — Unified SQLite storage, versioned migrations, and Turkish-safe FTS5 memory.

Zero external dependencies (Python 3.9+ stdlib only).
All tables live inside the single local `<LUMA_LIFE_HOME>/luma.db` file so snapshots
and backups automatically cover tasks, notes, expenses, memories, and gate receipts.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 5
DEFAULT_CURRENCY = "TRY"
DEFAULT_MONTHLY_CAP = 0.0
VALID_KINDS = ("fact", "decision", "preference", "lesson", "project_context", "anti_loop")
VALID_PRIORITIES = ("low", "normal", "high")

_TR_FOLD_TABLE = str.maketrans({
    "İ": "i",
    "I": "i",
    "ı": "i",
    "Ş": "s",
    "ş": "s",
    "Ğ": "g",
    "ğ": "g",
    "Ü": "u",
    "ü": "u",
    "Ö": "o",
    "ö": "o",
    "Ç": "c",
    "ç": "c",
})

_FTS5_AVAILABLE: bool | None = None
_WORD_RE = re.compile(r"\S+")


def state_dir() -> Path:
    custom = os.environ.get("LUMA_LIFE_HOME")
    base = Path(custom).expanduser() if custom else (Path.home() / ".luma-life")
    if base.exists() and base.is_symlink():
        raise PermissionError("SYMLINK_ESCAPE_BLOCKED: state dir cannot be a symlink")
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    return base


def db_path() -> Path:
    return state_dir() / "luma.db"


def now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def normalize_search_text(text: str) -> str:
    """Fold Turkish diacritics/dotted-I consistently and collapse whitespace."""
    folded = text.translate(_TR_FOLD_TABLE).lower()
    return " ".join(folded.split())


def supports_fts5() -> bool:
    """Probe the active Python sqlite3 runtime directly for FTS5 + bm25 support."""
    global _FTS5_AVAILABLE
    if _FTS5_AVAILABLE is not None:
        return _FTS5_AVAILABLE
    try:
        conn = sqlite3.connect(":memory:")
        try:
            conn.execute('CREATE VIRTUAL TABLE _probe USING fts5(x, tokenize="unicode61 remove_diacritics 2")')
            conn.execute("INSERT INTO _probe VALUES (?)", ("sehir butcesi",))
            rows = conn.execute("SELECT x, bm25(_probe) FROM _probe WHERE _probe MATCH ?", ('"sehir"',)).fetchall()
            _FTS5_AVAILABLE = len(rows) == 1
        finally:
            conn.close()
    except sqlite3.Error:
        _FTS5_AVAILABLE = False
    return _FTS5_AVAILABLE


def build_safe_fts_query(raw_query: str) -> str:
    """Escape arbitrary user input into safe FTS5 literal phrases joined with AND."""
    norm = normalize_search_text(raw_query)
    if not norm:
        return ""
    tokens = _WORD_RE.findall(norm)
    # Strip trailing/leading punctuation-only fragments that produce empty tokens, keep symbols inside quotes.
    escaped_terms: list[str] = []
    for tok in tokens:
        # Remove null bytes and escape double quotes per FTS5 syntax
        clean = tok.replace("\x00", "").replace('"', '""').strip()
        if not clean:
            continue
        escaped_terms.append(f'"{clean}"')
    return " AND ".join(escaped_terms)


def _apply_migrations(conn: sqlite3.Connection) -> None:
    """Concurrency-safe schema migration using PRAGMA user_version and BEGIN IMMEDIATE."""
    current_version = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if current_version >= SCHEMA_VERSION:
        return

    conn.execute("BEGIN IMMEDIATE")
    try:
        current_version = int(conn.execute("PRAGMA user_version").fetchone()[0])
        if current_version < 1:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    due_date TEXT NOT NULL DEFAULT '',
                    priority TEXT NOT NULL DEFAULT 'normal',
                    done INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL DEFAULT '',
                    project TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL DEFAULT '',
                    tag TEXT NOT NULL DEFAULT 'general',
                    created_at TEXT NOT NULL,
                    project TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    month TEXT NOT NULL,
                    amount REAL NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'TRY',
                    category TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            # Upgrade pre-v3 databases cleanly if columns were missing
            for table in ("tasks", "notes"):
                cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
                if "project" not in cols:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN project TEXT NOT NULL DEFAULT ''")
            exp_cols = {r[1] for r in conn.execute("PRAGMA table_info(expenses)").fetchall()}
            if "currency" not in exp_cols:
                conn.execute("ALTER TABLE expenses ADD COLUMN currency TEXT NOT NULL DEFAULT 'TRY'")

            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES ('monthly_cap', ?)",
                (str(DEFAULT_MONTHLY_CAP),),
            )
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES ('currency', ?)",
                (DEFAULT_CURRENCY,),
            )
            conn.execute("PRAGMA user_version = 1")
            current_version = 1

        if current_version < 2:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL DEFAULT 'fact',
                    project TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    search_norm TEXT NOT NULL,
                    tags TEXT NOT NULL DEFAULT '',
                    importance INTEGER NOT NULL DEFAULT 3,
                    source TEXT NOT NULL DEFAULT 'user',
                    confidence REAL NOT NULL DEFAULT 1.0,
                    supersedes_id INTEGER,
                    signature TEXT NOT NULL DEFAULT '',
                    expires_at TEXT NOT NULL DEFAULT '',
                    verified_at TEXT NOT NULL DEFAULT '',
                    archived INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_memories_project_active ON memories (project, archived, importance DESC, updated_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_memories_signature ON memories (signature, archived)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS gate_receipts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project TEXT NOT NULL DEFAULT '',
                    root_path TEXT NOT NULL DEFAULT '',
                    policy_version TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    score INTEGER NOT NULL DEFAULT 0,
                    head_sha TEXT NOT NULL DEFAULT '',
                    index_tree_sha TEXT NOT NULL DEFAULT '',
                    worktree_diff_sha TEXT NOT NULL DEFAULT '',
                    summary_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES ('memory_revision', '0')"
            )
            if supports_fts5():
                conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                        title_norm,
                        content_norm,
                        tags_norm,
                        tokenize='unicode61 remove_diacritics 2'
                    )
                    """
                )
            conn.execute("PRAGMA user_version = 2")
            current_version = 2

        if current_version < 3:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS plans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project TEXT NOT NULL DEFAULT '',
                    kind TEXT NOT NULL DEFAULT 'prd',
                    title TEXT NOT NULL,
                    domain TEXT NOT NULL DEFAULT 'general',
                    skill_level TEXT NOT NULL DEFAULT 'beginner',
                    language TEXT NOT NULL DEFAULT 'tr',
                    summary TEXT NOT NULL DEFAULT '',
                    scope_in TEXT NOT NULL DEFAULT '',
                    scope_out TEXT NOT NULL DEFAULT '',
                    acceptance_criteria TEXT NOT NULL DEFAULT '',
                    custom_sections_json TEXT NOT NULL DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_plans_project_status ON plans (project, status, updated_at DESC)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS milestones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plan_id INTEGER NOT NULL,
                    project TEXT NOT NULL DEFAULT '',
                    code TEXT NOT NULL DEFAULT 'M1',
                    title TEXT NOT NULL,
                    deliverable TEXT NOT NULL DEFAULT '',
                    due_date TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending',
                    position INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_milestones_plan_pos ON milestones (plan_id, position, id)"
            )
            conn.execute("PRAGMA user_version = 3")
            current_version = 3

        if current_version < 4:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS handoffs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL,
                    done_summary TEXT NOT NULL DEFAULT '',
                    next_steps TEXT NOT NULL DEFAULT '',
                    blockers TEXT NOT NULL DEFAULT '',
                    decisions TEXT NOT NULL DEFAULT '',
                    touched_files TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_handoffs_project_created ON handoffs (project, id DESC)"
            )
            conn.execute("PRAGMA user_version = 4")
            current_version = 4

        if current_version < 5:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS friction_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project TEXT NOT NULL DEFAULT '',
                    tool TEXT NOT NULL DEFAULT 'luma',
                    fingerprint TEXT NOT NULL,
                    summary TEXT NOT NULL DEFAULT '',
                    session_id TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    minutes_lost INTEGER NOT NULL DEFAULT 0,
                    UNIQUE (project, fingerprint, session_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS friction_improvements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project TEXT NOT NULL DEFAULT '',
                    fingerprint TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'candidate',
                    decision TEXT NOT NULL DEFAULT '',
                    applied_at TEXT NOT NULL DEFAULT '',
                    review_at TEXT NOT NULL DEFAULT '',
                    UNIQUE (project, fingerprint)
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_friction_proj_fp ON friction_events (project, fingerprint)"
            )
            conn.execute("PRAGMA user_version = 5")
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def get_conn(*, read_only: bool = False) -> sqlite3.Connection:
    path = db_path()
    if read_only and path.is_file():
        conn = sqlite3.connect(str(path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn

    conn = sqlite3.connect(str(path), timeout=5.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    try:
        conn.execute("PRAGMA journal_mode = WAL")
    except sqlite3.Error:
        pass
    _apply_migrations(conn)
    # Restore default autocommit-off behavior for callers using conn.commit()
    conn.isolation_level = ""
    return conn


def get_revision(conn: sqlite3.Connection | None = None) -> int:
    owns = conn is None
    c = conn if conn is not None else get_conn()
    try:
        row = c.execute("SELECT value FROM settings WHERE key = 'memory_revision'").fetchone()
        return int(row["value"]) if row else 0
    except (sqlite3.Error, ValueError, TypeError):
        return 0
    finally:
        if owns:
            c.close()


def _bump_revision(conn: sqlite3.Connection) -> int:
    rev = get_revision(conn) + 1
    conn.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('memory_revision', ?)",
        (str(rev),),
    )
    return rev


def _has_fts_table(conn: sqlite3.Connection) -> bool:
    if not supports_fts5():
        return False
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'memories_fts'"
    ).fetchone()
    return row is not None


def _ensure_fts_row(conn: sqlite3.Connection, row_id: int, title: str, content: str, tags: str) -> None:
    if not _has_fts_table(conn):
        return
    conn.execute("DELETE FROM memories_fts WHERE rowid = ?", (row_id,))
    conn.execute(
        "INSERT INTO memories_fts (rowid, title_norm, content_norm, tags_norm) VALUES (?, ?, ?, ?)",
        (
            row_id,
            normalize_search_text(title),
            normalize_search_text(content),
            normalize_search_text(tags),
        ),
    )


def _delete_fts_row(conn: sqlite3.Connection, row_id: int) -> None:
    if not _has_fts_table(conn):
        return
    conn.execute("DELETE FROM memories_fts WHERE rowid = ?", (row_id,))


def _row_to_memory(row: sqlite3.Row, score: float | None = None) -> dict[str, Any]:
    out = {
        "id": int(row["id"]),
        "kind": str(row["kind"]),
        "project": str(row["project"]),
        "title": str(row["title"]),
        "content": str(row["content"]),
        "tags": str(row["tags"]),
        "importance": int(row["importance"]),
        "source": str(row["source"]),
        "confidence": float(row["confidence"]),
        "supersedes_id": row["supersedes_id"],
        "signature": str(row["signature"]),
        "expires_at": str(row["expires_at"]),
        "verified_at": str(row["verified_at"]),
        "archived": bool(row["archived"]),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
    }
    if score is not None:
        out["rank_score"] = round(float(score), 6)
    return out


def store_memory(
    *,
    title: str,
    content: str,
    kind: str = "fact",
    project: str = "",
    tags: str = "",
    importance: int = 3,
    source: str = "user",
    confidence: float = 1.0,
    supersedes_id: int | None = None,
    signature: str = "",
    expires_at: str = "",
) -> dict[str, Any]:
    title_clean = title.strip()
    content_clean = content.strip()
    if not title_clean or not content_clean:
        raise ValueError("Memory title and content cannot be empty.")
    kind_clean = kind.strip().lower()
    if kind_clean not in VALID_KINDS:
        raise ValueError(f"Invalid memory kind '{kind}'. Choose one of: {', '.join(VALID_KINDS)}.")
    proj_clean = project.strip()
    tags_clean = tags.strip()
    imp = max(1, min(5, int(importance)))
    conf = max(0.0, min(1.0, float(confidence)))
    sig_clean = signature.strip()
    norm = normalize_search_text(f"{title_clean} {content_clean} {tags_clean}")
    ts = now_iso()

    conn = get_conn()
    try:
        # Deduplicate exact active record within same (kind, project)
        existing = conn.execute(
            """
            SELECT * FROM memories
            WHERE archived = 0 AND kind = ? AND project = ? AND title = ? AND content = ?
            LIMIT 1
            """,
            (kind_clean, proj_clean, title_clean, content_clean),
        ).fetchone()
        if existing:
            return {"created": False, "deduplicated": True, "memory": _row_to_memory(existing)}

        cur = conn.execute(
            """
            INSERT INTO memories (
                kind, project, title, content, search_norm, tags,
                importance, source, confidence, supersedes_id, signature,
                expires_at, verified_at, archived, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                kind_clean, proj_clean, title_clean, content_clean, norm, tags_clean,
                imp, source.strip() or "user", conf, supersedes_id, sig_clean,
                expires_at.strip(), ts, ts, ts,
            ),
        )
        new_id = int(cur.lastrowid)
        _ensure_fts_row(conn, new_id, title_clean, content_clean, tags_clean)
        rev = _bump_revision(conn)
        conn.commit()
        row = conn.execute("SELECT * FROM memories WHERE id = ?", (new_id,)).fetchone()
        return {"created": True, "deduplicated": False, "revision": rev, "memory": _row_to_memory(row)}
    finally:
        conn.close()


def archive_memory(memory_id: int, *, archived: bool = True) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM memories WHERE id = ?", (int(memory_id),)).fetchone()
        if not row:
            raise ValueError(f"Memory #{memory_id} not found.")
        conn.execute(
            "UPDATE memories SET archived = ?, updated_at = ? WHERE id = ?",
            (1 if archived else 0, now_iso(), int(memory_id)),
        )
        if archived:
            _delete_fts_row(conn, int(memory_id))
        else:
            _ensure_fts_row(conn, int(memory_id), str(row["title"]), str(row["content"]), str(row["tags"]))
        rev = _bump_revision(conn)
        conn.commit()
        updated = conn.execute("SELECT * FROM memories WHERE id = ?", (int(memory_id),)).fetchone()
        return {"ok": True, "revision": rev, "memory": _row_to_memory(updated)}
    finally:
        conn.close()


def search_memories(
    query: str = "",
    *,
    project: str = "",
    kind: str = "",
    limit: int = 15,
    include_archived: bool = False,
) -> dict[str, Any]:
    lim = max(1, min(100, int(limit)))
    proj = project.strip()
    k = kind.strip().lower()
    if k and k not in VALID_KINDS:
        raise ValueError(f"Invalid memory kind '{kind}'.")

    conn = get_conn()
    try:
        q_raw = query.strip()
        if not q_raw:
            clauses = []
            params: list[Any] = []
            if not include_archived:
                clauses.append("archived = 0")
            if proj:
                clauses.append("project = ?")
                params.append(proj)
            if k:
                clauses.append("kind = ?")
                params.append(k)
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            params.append(lim)
            rows = conn.execute(
                f"SELECT * FROM memories {where} ORDER BY importance DESC, updated_at DESC, id DESC LIMIT ?",
                params,
            ).fetchall()
            return {
                "search_mode": "list",
                "results": [_row_to_memory(r) for r in rows],
            }

        results_by_id: dict[int, dict[str, Any]] = {}
        mode = "fallback_like"
        q_norm = normalize_search_text(q_raw)

        if _has_fts_table(conn) and not include_archived:
            fts_q = build_safe_fts_query(q_raw)
            if fts_q:
                try:
                    clauses = ["memories_fts MATCH ?", "m.archived = 0"]
                    params = [fts_q]
                    if proj:
                        clauses.append("m.project = ?")
                        params.append(proj)
                    if k:
                        clauses.append("m.kind = ?")
                        params.append(k)
                    params.append(lim)
                    # Lower bm25 score is better in SQLite FTS5
                    rows = conn.execute(
                        f"""
                        SELECT m.*, bm25(memories_fts) AS rank_score
                        FROM memories_fts
                        JOIN memories m ON m.id = memories_fts.rowid
                        WHERE {' AND '.join(clauses)}
                        ORDER BY rank_score ASC, m.importance DESC, m.id DESC
                        LIMIT ?
                        """,
                        params,
                    ).fetchall()
                    for r in rows:
                        results_by_id[int(r["id"])] = _row_to_memory(r, score=float(r["rank_score"]))
                    mode = "fts5_bm25"
                except sqlite3.Error:
                    mode = "fallback_like"

        # Exact normalized substring & raw symbol fallback (catches C++, a-b, non-FTS environments)
        like_norm = f"%{q_norm}%"
        like_raw = f"%{q_raw}%"
        clauses = ["(search_norm LIKE ? OR title LIKE ? OR content LIKE ? OR tags LIKE ?)"]
        params = [like_norm, like_raw, like_raw, like_raw]
        if not include_archived:
            clauses.append("archived = 0")
        if proj:
            clauses.append("project = ?")
            params.append(proj)
        if k:
            clauses.append("kind = ?")
            params.append(k)
        params.append(lim)
        fallback_rows = conn.execute(
            f"""
            SELECT * FROM memories
            WHERE {' AND '.join(clauses)}
            ORDER BY importance DESC, updated_at DESC, id DESC
            LIMIT ?
            """,
            params,
        ).fetchall()
        for r in fallback_rows:
            mid = int(r["id"])
            if mid not in results_by_id:
                results_by_id[mid] = _row_to_memory(r)
                if mode == "fts5_bm25":
                    mode = "fts5_hybrid"

        items = list(results_by_id.values())[:lim]
        return {"search_mode": mode, "results": items}
    finally:
        conn.close()


def search_all(query: str, *, project: str = "", limit: int = 20) -> dict[str, Any]:
    lim = max(1, min(50, int(limit)))
    proj = project.strip()
    mem_res = search_memories(query, project=proj, limit=lim)
    q_norm = normalize_search_text(query.strip())
    q_raw = query.strip()

    conn = get_conn()
    try:
        tasks_out: list[dict[str, Any]] = []
        notes_out: list[dict[str, Any]] = []
        if q_raw:
            like_raw = f"%{q_raw}%"
            t_clauses = ["(title LIKE ? OR project LIKE ?)"]
            t_params: list[Any] = [like_raw, like_raw]
            n_clauses = ["(title LIKE ? OR body LIKE ? OR tag LIKE ?)"]
            n_params: list[Any] = [like_raw, like_raw, like_raw]
            if proj:
                t_clauses.append("project = ?")
                t_params.append(proj)
                n_clauses.append("project = ?")
                n_params.append(proj)
            t_rows = conn.execute(
                f"SELECT id, title, due_date, priority, done, project FROM tasks WHERE {' AND '.join(t_clauses)} ORDER BY done ASC, id DESC LIMIT ?",
                [*t_params, lim],
            ).fetchall()
            n_rows = conn.execute(
                f"SELECT id, title, body, tag, project, created_at FROM notes WHERE {' AND '.join(n_clauses)} ORDER BY id DESC LIMIT ?",
                [*n_params, lim],
            ).fetchall()
            # Ensure Turkish-normalized matching works for tasks & notes too
            if not t_rows and q_norm:
                all_t_clauses = "WHERE project = ?" if proj else ""
                all_t_params = [proj] if proj else []
                for r in conn.execute(
                    f"SELECT id, title, due_date, priority, done, project FROM tasks {all_t_clauses} ORDER BY id DESC LIMIT 200",
                    all_t_params,
                ).fetchall():
                    if q_norm in normalize_search_text(str(r["title"])):
                        tasks_out.append(dict(r))
                        if len(tasks_out) >= lim:
                            break
            else:
                tasks_out = [dict(r) for r in t_rows]

            if not n_rows and q_norm:
                all_n_clauses = "WHERE project = ?" if proj else ""
                all_n_params = [proj] if proj else []
                for r in conn.execute(
                    f"SELECT id, title, body, tag, project, created_at FROM notes {all_n_clauses} ORDER BY id DESC LIMIT 200",
                    all_n_params,
                ).fetchall():
                    blob = normalize_search_text(f"{r['title']} {r['body']} {r['tag']}")
                    if q_norm in blob:
                        notes_out.append(dict(r))
                        if len(notes_out) >= lim:
                            break
            else:
                notes_out = [dict(r) for r in n_rows]
        return {
            "query": q_raw,
            "project": proj,
            "search_mode": mem_res["search_mode"],
            "memories": mem_res["results"],
            "tasks": tasks_out,
            "notes": notes_out,
        }
    finally:
        conn.close()


def record_gate_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    fp = receipt.get("fingerprint") or {}
    conn = get_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO gate_receipts (
                project, root_path, policy_version, verdict, score,
                head_sha, index_tree_sha, worktree_diff_sha, summary_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(receipt.get("project", "")),
                str(receipt.get("root_path", "")),
                str(receipt.get("policy_version", "luma-gate-v1")),
                str(receipt.get("verdict", "FAIL")),
                int(receipt.get("score", 0)),
                str(fp.get("head_sha", "")),
                str(fp.get("index_tree_sha", "")),
                str(fp.get("worktree_diff_sha", "")),
                json.dumps(receipt, ensure_ascii=False),
                str(receipt.get("timestamp", now_iso())),
            ),
        )
        _bump_revision(conn)
        conn.commit()
        return {"id": int(cur.lastrowid), "verdict": str(receipt.get("verdict", "FAIL"))}
    finally:
        conn.close()


def latest_gate_receipt(project: str = "") -> dict[str, Any] | None:
    proj = project.strip()
    conn = get_conn()
    try:
        if proj:
            row = conn.execute(
                "SELECT * FROM gate_receipts WHERE project = ? ORDER BY id DESC LIMIT 1",
                (proj,),
            ).fetchone()
        else:
            row = conn.execute("SELECT * FROM gate_receipts ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            return None
        return {
            "id": int(row["id"]),
            "project": str(row["project"]),
            "policy_version": str(row["policy_version"]),
            "verdict": str(row["verdict"]),
            "score": int(row["score"]),
            "head_sha": str(row["head_sha"]),
            "index_tree_sha": str(row["index_tree_sha"]),
            "worktree_diff_sha": str(row["worktree_diff_sha"]),
            "created_at": str(row["created_at"]),
        }
    finally:
        conn.close()


def list_projects() -> list[str]:
    conn = get_conn()
    try:
        names: set[str] = set()
        for table in ("tasks", "notes", "memories", "plans", "handoffs"):
            for r in conn.execute(f"SELECT DISTINCT project FROM {table} WHERE project != ''").fetchall():
                names.add(str(r["project"]))
        return sorted(names)
    finally:
        conn.close()


def compute_weekly_insights(project: str = "") -> dict[str, Any]:
    proj = project.strip()
    today = dt.date.today()
    week_ago = (today - dt.timedelta(days=6)).isoformat()
    stale_cutoff = (today - dt.timedelta(days=14)).isoformat()
    month = today.strftime("%Y-%m")

    conn = get_conn()
    try:
        if proj:
            done_7d = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 1 AND completed_at >= ? AND project = ?",
                    (week_ago, proj),
                ).fetchone()[0]
            )
            overdue = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 0 AND due_date != '' AND due_date < ? AND project = ?",
                    (today.isoformat(), proj),
                ).fetchone()[0]
            )
            stale = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 0 AND created_at < ? AND project = ?",
                    (stale_cutoff, proj),
                ).fetchone()[0]
            )
        else:
            done_7d = int(
                conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 1 AND completed_at >= ?", (week_ago,)).fetchone()[0]
            )
            overdue = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 0 AND due_date != '' AND due_date < ?",
                    (today.isoformat(),),
                ).fetchone()[0]
            )
            stale = int(
                conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 0 AND created_at < ?", (stale_cutoff,)).fetchone()[0]
            )

        top_cat_row = conn.execute(
            "SELECT category, currency, SUM(amount) AS subtotal FROM expenses WHERE month = ? GROUP BY category, currency ORDER BY subtotal DESC LIMIT 1",
            (month,),
        ).fetchone()
        top_proj_row = conn.execute(
            "SELECT project, COUNT(*) AS cnt FROM tasks WHERE done = 0 AND project != '' GROUP BY project ORDER BY cnt DESC LIMIT 1"
        ).fetchone()

        return {
            "completed_7d": done_7d,
            "overdue_count": overdue,
            "stale_tasks_14d": stale,
            "top_expense_category": (
                {"category": str(top_cat_row["category"]), "amount": round(float(top_cat_row["subtotal"]), 2), "currency": str(top_cat_row["currency"])}
                if top_cat_row
                else None
            ),
            "busiest_project": (
                {"project": str(top_proj_row["project"]), "open_tasks": int(top_proj_row["cnt"])}
                if top_proj_row
                else None
            ),
        }
    finally:
        conn.close()


def bootstrap_context(
    *,
    project: str = "",
    since_revision: int | None = None,
    profile: dict[str, Any] | None = None,
    pending_upgrades_count: int = 0,
) -> dict[str, Any]:
    """Single-call session resume context with incremental revision support."""
    proj = project.strip()
    prof = profile or {}
    budget_mode = str(prof.get("budget_mode", "balanced")).strip().lower()
    is_eco = budget_mode == "eco"
    task_limit = 5 if is_eco else 10
    mem_limit = 4 if is_eco else 8
    loop_limit = 3 if is_eco else 5
    plan_limit = 3 if is_eco else 5
    conn = get_conn()
    try:
        rev = get_revision(conn)
        if since_revision is not None and int(since_revision) == rev:
            return {
                "revision": rev,
                "unchanged": True,
                "project": proj,
                "budget_mode": budget_mode,
            }

        today = dt.date.today().isoformat()
        if proj:
            open_tasks = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT id, title, due_date, priority, project
                    FROM tasks
                    WHERE done = 0 AND project = ?
                    ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                             CASE WHEN due_date = '' THEN 1 ELSE 0 END, due_date ASC, id ASC
                    LIMIT ?
                    """,
                    (proj, task_limit),
                ).fetchall()
            ]
            overdue_count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 0 AND due_date != '' AND due_date < ? AND project = ?",
                    (today, proj),
                ).fetchone()[0]
            )
            recent_mems = [
                _row_to_memory(r)
                for r in conn.execute(
                    """
                    SELECT * FROM memories
                    WHERE archived = 0 AND (project = ? OR project = '')
                    ORDER BY importance DESC, updated_at DESC, id DESC
                    LIMIT ?
                    """,
                    (proj, mem_limit),
                ).fetchall()
            ]
            anti_loops = [
                _row_to_memory(r)
                for r in conn.execute(
                    """
                    SELECT * FROM memories
                    WHERE archived = 0 AND kind = 'anti_loop' AND (project = ? OR project = '')
                    ORDER BY importance DESC, updated_at DESC, id DESC
                    LIMIT ?
                    """,
                    (proj, loop_limit),
                ).fetchall()
            ]
        else:
            open_tasks = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT id, title, due_date, priority, project
                    FROM tasks
                    WHERE done = 0
                    ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                             CASE WHEN due_date = '' THEN 1 ELSE 0 END, due_date ASC, id ASC
                    LIMIT ?
                    """,
                    (task_limit,),
                ).fetchall()
            ]
            overdue_count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tasks WHERE done = 0 AND due_date != '' AND due_date < ?",
                    (today,),
                ).fetchone()[0]
            )
            recent_mems = [
                _row_to_memory(r)
                for r in conn.execute(
                    "SELECT * FROM memories WHERE archived = 0 ORDER BY importance DESC, updated_at DESC, id DESC LIMIT ?",
                    (mem_limit,),
                ).fetchall()
            ]
            anti_loops = [
                _row_to_memory(r)
                for r in conn.execute(
                    "SELECT * FROM memories WHERE archived = 0 AND kind = 'anti_loop' ORDER BY importance DESC, updated_at DESC, id DESC LIMIT ?",
                    (loop_limit,),
                ).fetchall()
            ]
    finally:
        conn.close()

    active_plans: list[dict[str, Any]] = []
    try:
        c2 = get_conn()
        try:
            if proj:
                p_rows = c2.execute(
                    "SELECT id, project, kind, title, status FROM plans WHERE status IN ('draft','active') AND project = ? ORDER BY updated_at DESC, id DESC LIMIT ?",
                    (proj, plan_limit),
                ).fetchall()
            else:
                p_rows = c2.execute(
                    "SELECT id, project, kind, title, status FROM plans WHERE status IN ('draft','active') ORDER BY updated_at DESC, id DESC LIMIT ?",
                    (plan_limit,),
                ).fetchall()
            for pr in p_rows:
                ms = c2.execute(
                    "SELECT code, title, status FROM milestones WHERE plan_id = ? ORDER BY position ASC, id ASC",
                    (int(pr["id"]),),
                ).fetchall()
                done_ms = sum(1 for m in ms if m["status"] == "done")
                next_ms = next(({"code": str(m["code"]), "title": str(m["title"])} for m in ms if m["status"] != "done"), None)
                active_plans.append({
                    "id": int(pr["id"]),
                    "project": str(pr["project"]),
                    "kind": str(pr["kind"]),
                    "title": str(pr["title"]),
                    "status": str(pr["status"]),
                    "milestone_progress": f"{done_ms}/{len(ms)}",
                    "next_milestone": next_ms,
                })
        finally:
            c2.close()
    except sqlite3.Error:
        active_plans = []

    latest_handoff_item: dict[str, Any] | None = None
    try:
        c3 = get_conn()
        try:
            if proj:
                h_row = c3.execute(
                    "SELECT * FROM handoffs WHERE project = ? ORDER BY id DESC LIMIT 1",
                    (proj,),
                ).fetchone()
            else:
                h_row = c3.execute("SELECT * FROM handoffs ORDER BY id DESC LIMIT 1").fetchone()
            if h_row:
                latest_handoff_item = dict(h_row)
        finally:
            c3.close()
    except sqlite3.Error:
        latest_handoff_item = None

    voice_styles: list[str] = []
    try:
        import luma_voice

        voice_styles = luma_voice.list_styles()
    except Exception:
        voice_styles = []

    return {
        "revision": rev,
        "unchanged": False,
        "project": proj,
        "budget_mode": budget_mode,
        "search_mode": "fts5_bm25" if supports_fts5() else "fallback_like",
        "profile": prof,
        "voice_styles": voice_styles,
        "open_tasks": open_tasks,
        "overdue_count": overdue_count,
        "recent_memories": recent_mems,
        "anti_loop_fixes": anti_loops,
        "active_plans": active_plans,
        "latest_handoff": latest_handoff_item,
        "latest_gate_receipt": latest_gate_receipt(proj),
        "pending_upgrades_count": int(pending_upgrades_count),
    }
