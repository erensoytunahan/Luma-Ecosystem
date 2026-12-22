#!/usr/bin/env python3
"""Luma Gate — Deterministic stack detector, static security/slop scanner, and receipt verifier.

Zero external dependencies (Python 3.9+ stdlib only).
Security invariant:
  - `detect_stack()` and `scan_repo()` are 100% static file checks (never run project code).
  - `verify_repo()` runs an explicit test command ONLY when invoked via CLI.
  - Matched secrets are ALWAYS redacted in scan output.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

POLICY_VERSION = "luma-gate-v1"
MAX_FILE_BYTES = 1_048_576  # 1 MB
SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "coverage",
    ".pytest_cache",
    "target",
}
SCANNABLE_EXTS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".json", ".yaml", ".yml",
    ".toml", ".env", ".sh", ".ps1", ".go", ".rs", ".java", ".kt", ".swift", ".dart",
    ".html", ".css", ".md", ".txt", ".sql",
}

SECRET_PATTERNS: list[tuple[str, str, re.Pattern[str], int]] = [
    ("aws-access-key", "critical", re.compile(r"\b" + "AK" + r"IA[0-9A-Z]{16}\b"), 25),
    ("openai-key", "critical", re.compile(r"\bsk" + r"-(?:proj-)?[A-Za-z0-9_-]{20,}\b"), 25),
    ("anthropic-key", "critical", re.compile(r"\bsk" + r"-ant-[A-Za-z0-9_-]{20,}\b"), 25),
    ("stripe-live-key", "critical", re.compile(r"\bsk" + r"_live_[A-Za-z0-9]{16,}\b"), 25),
    ("github-token", "critical", re.compile(r"\b(?:" + "gh" + "p|" + "gh" + "o|" + "gh" + "u|" + "gh" + "s|" + "gh" + r"r)_[A-Za-z0-9]{30,}\b"), 25),
    ("google-api-key", "high", re.compile(r"\b" + "AI" + r"za[0-9A-Za-z_-]{35}\b"), 20),
    ("private-key-header", "critical", re.compile(("-" * 5) + "BEG" + r"IN (?:RSA |EC |OPENSSH |DSA )?" + "PRIV" + "ATE " + "KEY" + ("-" * 5)), 30),
    (
        "hardcoded-secret",
        "high",
        re.compile(
            r"""(?i)\b(?:password|passwd|api_secret|client_secret|access_token|secret_key)\b\s*[:=]\s*["']([^"'\s]{10,})["']"""
        ),
        15,
    ),
]

CODE_PATTERNS: list[tuple[str, str, re.Pattern[str], int, str]] = [
    ("eval-call", "high", re.compile(r"(?<!\.)\bev" + r"al\s*\("), 10, "Avoid dynamic evaluation calls; parse structured data safely."),
    ("exec-call", "high", re.compile(r"(?<!\.)\bex" + r"ec\s*\("), 10, "Avoid dynamic code execution calls; use explicit dispatch."),
    ("subprocess-shell-true", "high", re.compile(r"subprocess\.[A-Za-z_]+\([^)]*shell\s*=\s*True"), 12, "Use list args with shell=False."),
    ("tls-verify-false", "high", re.compile(r"\bverify\s*=\s*False\b"), 12, "Do not disable TLS certificate verification."),
    ("pickle-loads", "high", re.compile(r"\bpickle\.loads?\s*\("), 12, "Avoid untrusted pickle deserialization."),
    ("dom-innerhtml", "medium", re.compile(r"\.innerHTML\s*="), 8, "Prefer textContent or strict HTML escaping."),
]

SLOP_PATTERNS: list[tuple[str, str, re.Pattern[str], int, str]] = [
    ("merge-conflict", "high", re.compile(r"^(?:<{7}|>{7})\s"), 15, "Unresolved Git merge conflict marker."),
    ("placeholder-todo", "low", re.compile(r"\bTODO:\s*implement\b", re.I), 2, "Unfinished placeholder stub left in code."),
    ("bare-not-implemented", "low", re.compile(r"\braise\s+NotImplementedError\s*\(\s*\)"), 2, "Unimplemented stub method."),
]


def _redact(value: str) -> str:
    if len(value) <= 8:
        return "****"
    return f"{value[:4]}****{value[-2:]}"


def _now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def detect_stack(root: Path) -> dict[str, Any]:
    base = root.expanduser().resolve()
    stacks: list[str] = []
    manifests: list[str] = []
    suggested_test = ""

    def has(rel: str) -> bool:
        p = base / rel
        if p.exists():
            manifests.append(rel)
            return True
        return False

    if has("package.json"):
        stacks.append("node")
        try:
            pkg = json.loads((base / "package.json").read_text(encoding="utf-8"))
            deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            if "next" in deps:
                stacks.append("nextjs")
            if "react" in deps:
                stacks.append("react")
            if "typescript" in deps or has("tsconfig.json"):
                stacks.append("typescript")
            if "test" in (pkg.get("scripts") or {}):
                suggested_test = "npm test"
        except (OSError, ValueError):
            pass

    if has("pyproject.toml") or has("requirements.txt") or has("setup.py") or has("doctor.py"):
        stacks.append("python")
        if not suggested_test:
            suggested_test = "python3 doctor.py --package-only --test" if (base / "doctor.py").is_file() else "python3 -m unittest"
    if has("pubspec.yaml"):
        stacks.append("flutter")
        suggested_test = suggested_test or "flutter test"
    if has("go.mod"):
        stacks.append("go")
        suggested_test = suggested_test or "go test ./..."
    if has("Cargo.toml"):
        stacks.append("rust")
        suggested_test = suggested_test or "cargo test"
    if has("Dockerfile") or has("docker-compose.yml") or has("compose.yml"):
        stacks.append("docker")
    if has("project.godot"):
        stacks.append("godot")
    if (base / "Assets").is_dir() and (base / "ProjectSettings").is_dir():
        stacks.append("unity")
        manifests.append("ProjectSettings/")
    if (base / ".git").exists():
        stacks.append("git")

    return {
        "root": str(base),
        "stacks": sorted(set(stacks)),
        "manifests": sorted(set(manifests)),
        "suggested_test": suggested_test,
    }


def _iter_scannable_files(base: Path, *, staged_only: bool = False) -> tuple[list[Path], list[dict[str, Any]]]:
    warnings: list[dict[str, Any]] = []
    if staged_only and (base / ".git").exists():
        res = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "-z"],
            cwd=str(base),
            capture_output=True,
        )
        if res.returncode != 0:
            return [], warnings
        candidates = [base / p.decode("utf-8", errors="ignore") for p in res.stdout.split(b"\x00") if p]
    else:
        candidates = []
        for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
            dirnames[:] = [d for d in sorted(dirnames) if d not in SKIP_DIRS]
            for name in sorted(filenames):
                candidates.append(Path(dirpath) / name)

    files: list[Path] = []
    for p in candidates:
        if p.is_symlink():
            try:
                resolved = p.resolve()
                if resolved != base and base not in resolved.parents:
                    warnings.append({
                        "id": "symlink-escape",
                        "severity": "high",
                        "file": str(p.relative_to(base)) if p.is_relative_to(base) else str(p),
                        "line": 0,
                        "message": "Symlink points outside project root and was skipped.",
                        "signature": "symlink-escape",
                    })
            except OSError:
                pass
            continue
        if not p.is_file():
            continue
        if p.suffix.lower() not in SCANNABLE_EXTS and not p.name.startswith(".env"):
            continue
        try:
            if p.stat().st_size > MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        files.append(p)
    return files, warnings


def _is_self_scanner_file(rel: str) -> bool:
    norm = rel.replace("\\", "/")
    return norm.endswith("luma_gate.py") or norm.endswith("test_luma_v3_architecture.py")


def scan_repo(root: Path, *, staged_only: bool = False) -> dict[str, Any]:
    """Strictly static scan for secrets, risky patterns, symlink escapes, and AI slop."""
    base = root.expanduser().resolve()
    if not base.is_dir():
        raise ValueError(f"Directory not found: {base}")

    stack = detect_stack(base)
    files, findings = _iter_scannable_files(base, staged_only=staged_only)
    penalty = sum(12 for f in findings if f["severity"] == "high")

    for path in files:
        try:
            rel = str(path.relative_to(base))
        except ValueError:
            rel = path.name
        if _is_self_scanner_file(rel):
            continue
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw[:4096]:
            continue
        text = raw.decode("utf-8", errors="ignore")
        is_code = path.suffix.lower() in {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".sh", ".ps1", ".go", ".rs"}
        is_doc = path.suffix.lower() in {".md", ".txt"}

        for lineno, line in enumerate(text.splitlines(), 1):
            # Secrets (check all text files)
            for rule_id, sev, rx, pts in SECRET_PATTERNS:
                m = rx.search(line)
                if m:
                    matched = m.group(1) if m.groups() else m.group(0)
                    # Ignore obvious placeholders
                    if any(ph in matched.lower() for ph in ("example", "placeholder", "your_", "xxxx", "<token>")):
                        continue
                    penalty += pts
                    findings.append({
                        "id": rule_id,
                        "severity": sev,
                        "file": rel,
                        "line": lineno,
                        "message": f"Possible {rule_id} detected (redacted: {_redact(matched)}).",
                        "signature": hashlib.sha256(f"{rule_id}:{rel}".encode()).hexdigest()[:12],
                    })
                    break

            # Dangerous code patterns (skip markdown docs to avoid flagging documentation examples)
            if is_code and not is_doc:
                for rule_id, sev, rx, pts, msg in CODE_PATTERNS:
                    if rx.search(line):
                        penalty += pts
                        findings.append({
                            "id": rule_id,
                            "severity": sev,
                            "file": rel,
                            "line": lineno,
                            "message": msg,
                            "signature": hashlib.sha256(f"{rule_id}:{rel}".encode()).hexdigest()[:12],
                        })

            # Slop checks
            for rule_id, sev, rx, pts, msg in SLOP_PATTERNS:
                if rule_id == "merge-conflict" or is_code:
                    if rx.search(line):
                        penalty += pts
                        findings.append({
                            "id": rule_id,
                            "severity": sev,
                            "file": rel,
                            "line": lineno,
                            "message": msg,
                            "signature": hashlib.sha256(f"{rule_id}:{rel}".encode()).hexdigest()[:12],
                        })

    score = max(0, 100 - penalty)
    has_blocker = any(f["severity"] in ("critical", "high") for f in findings)
    return {
        "policy_version": POLICY_VERSION,
        "root": str(base),
        "staged_only": staged_only,
        "scanned_files": len(files),
        "score": score,
        "passed": not has_blocker,
        "findings": findings,
        "stack": stack["stacks"],
        "timestamp": _now_iso(),
    }


def compute_fingerprint(root: Path) -> dict[str, str]:
    base = root.expanduser().resolve()
    if (base / ".git").exists():
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(base), capture_output=True, text=True)
        tree = subprocess.run(["git", "write-tree"], cwd=str(base), capture_output=True, text=True)
        diff = subprocess.run(["git", "diff", "--binary"], cwd=str(base), capture_output=True)
        cached = subprocess.run(["git", "diff", "--cached", "--binary"], cwd=str(base), capture_output=True)
        diff_sha = hashlib.sha256(diff.stdout + b"\x00" + cached.stdout).hexdigest()[:16]
        return {
            "head_sha": head.stdout.strip() if head.returncode == 0 else "",
            "index_tree_sha": tree.stdout.strip() if tree.returncode == 0 else "",
            "worktree_diff_sha": diff_sha,
        }
    files, _ = _iter_scannable_files(base)
    digest = hashlib.sha256()
    for p in files:
        digest.update(str(p.relative_to(base)).encode("utf-8"))
        try:
            digest.update(p.read_bytes())
        except OSError:
            continue
    return {
        "head_sha": "",
        "index_tree_sha": "",
        "worktree_diff_sha": digest.hexdigest()[:16],
    }


def verify_repo(
    root: Path,
    *,
    test_cmd: list[str] | None = None,
    timeout: int = 120,
    project: str = "",
) -> dict[str, Any]:
    """CLI-only verifier binding static scan + optional test run to exact content-tree fingerprint."""
    base = root.expanduser().resolve()
    fp = compute_fingerprint(base)
    scan = scan_repo(base)

    test_result: dict[str, Any] = {"requested": bool(test_cmd), "passed": True, "exit_code": 0, "status": "not_requested"}
    if test_cmd:
        try:
            proc = subprocess.run(
                test_cmd,
                cwd=str(base),
                capture_output=True,
                text=True,
                timeout=max(5, int(timeout)),
                shell=False,
            )
            test_result = {
                "requested": True,
                "cmd": test_cmd,
                "passed": proc.returncode == 0,
                "exit_code": proc.returncode,
                "status": "pass" if proc.returncode == 0 else "fail",
            }
        except subprocess.TimeoutExpired:
            test_result = {
                "requested": True,
                "cmd": test_cmd,
                "passed": False,
                "exit_code": 124,
                "status": "timeout",
            }
        except OSError as exc:
            test_result = {
                "requested": True,
                "cmd": test_cmd,
                "passed": False,
                "exit_code": 127,
                "status": f"error: {exc}",
            }

    passed = bool(scan["passed"]) and bool(test_result["passed"])
    receipt = {
        "policy_version": POLICY_VERSION,
        "project": project or base.name,
        "root_path": str(base),
        "verdict": "PASS" if passed else "FAIL",
        "score": int(scan["score"]),
        "fingerprint": fp,
        "static_scan": {
            "passed": scan["passed"],
            "scanned_files": scan["scanned_files"],
            "finding_count": len(scan["findings"]),
        },
        "test_run": test_result,
        "timestamp": _now_iso(),
    }

    # Record receipt in shared local DB if luma_memory is available
    life_scripts = Path(__file__).resolve().parent.parent.parent / "luma-life" / "scripts"
    if life_scripts.is_dir() and str(life_scripts) not in sys.path:
        sys.path.insert(0, str(life_scripts))
    try:
        import luma_memory

        luma_memory.record_gate_receipt(receipt)
    except Exception:
        pass
    return receipt


def install_pre_commit_hook(root: Path) -> dict[str, Any]:
    base = root.expanduser().resolve()
    hook_dir = base / ".git" / "hooks"
    if not hook_dir.is_dir():
        raise ValueError(f"Not a Git repository: {base}")
    hook_path = hook_dir / "pre-commit"
    marker = "# luma-gate-managed"
    if hook_path.exists():
        existing = hook_path.read_text(encoding="utf-8", errors="ignore")
        if marker not in existing:
            raise ValueError("Existing unmanaged pre-commit hook found; refusing to overwrite.")
    script_path = Path(__file__).resolve()
    content = (
        "#!/usr/bin/env bash\n"
        f"{marker}\n"
        "set -euo pipefail\n"
        f'python3 "{script_path}" scan --staged .\n'
    )
    hook_path.write_text(content, encoding="utf-8")
    hook_path.chmod(0o755)
    return {"ok": True, "hook": str(hook_path)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="luma-gate", description="Deterministic stack, security, and verification gate")
    sub = parser.add_subparsers(dest="action", required=True)

    p_det = sub.add_parser("detect", help="Detect project stack (read-only)")
    p_det.add_argument("path", nargs="?", default=".")

    p_scan = sub.add_parser("scan", help="Run 100% static secret, safety, and slop scan")
    p_scan.add_argument("path", nargs="?", default=".")
    p_scan.add_argument("--staged", action="store_true", help="Scan staged Git files only")
    p_scan.add_argument("--json", action="store_true", help="Print JSON output")

    p_ver = sub.add_parser("verify", help="Create content-tree-bound verification receipt (CLI only)")
    p_ver.add_argument("path", nargs="?", default=".")
    p_ver.add_argument("--project", default="")
    p_ver.add_argument("--timeout", type=int, default=120)
    p_ver.add_argument("--test-cmd", nargs=argparse.REMAINDER, default=[], help="Explicit test command tokens")

    p_hook = sub.add_parser("install-hook", help="Install safe Luma pre-commit static scan hook")
    p_hook.add_argument("path", nargs="?", default=".")

    args = parser.parse_args(argv)
    try:
        if args.action == "detect":
            print(json.dumps(detect_stack(Path(args.path)), indent=2, ensure_ascii=False))
            return 0
        if args.action == "scan":
            res = scan_repo(Path(args.path), staged_only=args.staged)
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                verdict = "PASS" if res["passed"] else "FAIL"
                print(f"[Luma Gate] {verdict} | Score: {res['score']}/100 | Files: {res['scanned_files']} | Findings: {len(res['findings'])}")
                for f in res["findings"][:20]:
                    print(f"  - [{f['severity'].upper()}] {f['file']}:{f['line']} ({f['id']}) {f['message']}")
            return 0 if res["passed"] else 1
        if args.action == "verify":
            test_tokens = list(args.test_cmd or [])
            if test_tokens and test_tokens[0] == "--":
                test_tokens = test_tokens[1:]
            res = verify_repo(Path(args.path), test_cmd=test_tokens or None, timeout=args.timeout, project=args.project)
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0 if res["verdict"] == "PASS" else 1
        if args.action == "install-hook":
            out = install_pre_commit_hook(Path(args.path))
            print(f"[OK] Installed pre-commit hook: {out['hook']}")
            return 0
    except ValueError as exc:
        print(f"[ERR] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
