#!/usr/bin/env python3
"""Activate an extracted release without modifying the original checkout."""
import argparse
import subprocess
import sys
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-dir", type=Path, default=Path(__file__).resolve().parent,
                        help="Trusted local release folder (defaults to this release)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", "--dry-run", action="store_true")
    group.add_argument("--rollback", action="store_true")
    parser.add_argument("--branch", default="way_of_avci", help="Expected local Git branch")
    args = parser.parse_args(argv)
    root = args.from_dir.resolve()
    print(f"Luma Updater | local only | {args.branch} | {root}", flush=True)
    if not (root / "luma_setup.py").is_file():
        parser.error("Extract the complete 3.7 release into a separate directory first.")
    if (root / ".git").exists() and not (args.check or args.rollback):
        try:
            branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=root, text=True)
        except (OSError, subprocess.CalledProcessError):
            parser.error("Cannot check the release branch. Use an extracted package.")
        if branch.strip() != args.branch:
            parser.error("Unexpected branch. Select the correct release directory.")
    mode = "--check" if args.check else "--rollback" if args.rollback else "--repair"
    return subprocess.call([sys.executable, "-B", str(root / "luma_setup.py"), mode])


if __name__ == "__main__":
    sys.exit(main())
