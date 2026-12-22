#!/usr/bin/env python3
"""Luma Update — Safe snapshot-backed updater for the shared Luma core."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIFE_SCRIPTS = ROOT / "luma-life" / "scripts"
if str(LIFE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(LIFE_SCRIPTS))

import luma_evolve  # noqa: E402

DEFAULT_BRANCH = "way_of_avci"


def run_git(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="luma-update", description="Safe updater for Luma Ecosystem")
    parser.add_argument("--branch", default=DEFAULT_BRANCH, help=f"Target branch (default: {DEFAULT_BRANCH})")
    parser.add_argument("--check", action="store_true", help="Check status without pulling changes")
    parser.add_argument("--dry-run", action="store_true", help="Preview update actions without modifying files")
    args = parser.parse_args(argv)

    if not (ROOT / ".git").exists():
        print("[ERR] This Luma directory is not a Git repository.", file=sys.stderr)
        return 2

    status = run_git(["status", "--porcelain"])
    if status.returncode != 0:
        print(f"[ERR] git status failed: {status.stderr.strip()}", file=sys.stderr)
        return 2
    dirty = bool(status.stdout.strip())

    cur_branch = run_git(["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    print("Luma Updater")
    print("=" * 40)
    print(f"Current branch : {cur_branch}")
    print(f"Target branch  : {args.branch}")
    print(f"Working tree   : {'dirty (uncommitted changes)' if dirty else 'clean'}")

    if args.check or args.dry_run:
        if dirty:
            print("[WARN] Uncommitted local changes detected. Update would stop before pulling.")
        else:
            print(f"[OK] Ready to snapshot ~/.luma-life/ and pull origin/{args.branch} (ff-only).")
        return 0

    if dirty:
        print("[ERR] Refusing to update with uncommitted changes in the Git repo.", file=sys.stderr)
        print("      Commit or stash your changes first.", file=sys.stderr)
        return 1

    snapshot = luma_evolve.create_snapshot("pre-update")
    print(f"[OK] Snapshot created: {snapshot['id']}")

    pull = run_git(["pull", "--ff-only", "origin", args.branch])
    if pull.returncode != 0:
        print(f"[ERR] git pull failed: {pull.stderr.strip()}", file=sys.stderr)
        print(f"      Your local snapshot is safe at: {snapshot['path']}", file=sys.stderr)
        return 1
    print(pull.stdout.strip())

    doc = subprocess.run(
        [sys.executable, str(ROOT / "doctor.py"), "--package-only", "--test"],
        cwd=str(ROOT),
    )
    if doc.returncode != 0:
        print("[WARN] Post-update verification reported issues.", file=sys.stderr)
        return 1

    print("[OK] Luma Ecosystem updated and verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
