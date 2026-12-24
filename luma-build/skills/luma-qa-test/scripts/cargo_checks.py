"""Read-only static checks and related test suggestions."""
import ast
import shutil
import subprocess
import sys
from pathlib import Path

import json

# Optional mapping of source stems to space-separated test names.
rules_file = Path("test-rules.local.json")
RULES = json.loads(rules_file.read_text()) if rules_file.is_file() else {}


def changed():
    for args in (["diff", "HEAD", "--name-only", "-z"],
                 ["ls-files", "--others", "--exclude-standard", "-z"]):
        for name in subprocess.check_output(["git", *args]).decode().split("\0"):
            if name:
                yield name


def main(paths):
    root = Path.cwd()
    if not Path("tests").is_dir():
        sys.exit("Run at the project root containing the tests directory.")
    tests = {p.stem[5:]: p for p in Path("tests").glob("test_*")
             if p.suffix in (".py", ".cjs")}
    selected = set()
    failed = False
    ruff = Path.home() / ".luma-life/tools/ruff-0.17.8/bin/ruff"
    for name in sorted(set(paths or changed())):
        p = Path(name)
        if p.is_absolute() or not p.resolve().is_relative_to(root):
            sys.exit("Paths outside the project are not allowed.")
        if p.parent not in (Path("."), Path("static"), Path("tests"), Path("scripts")):
            continue
        if p.suffix not in (".py", ".js", ".cjs", ".css", ".html"):
            continue
        key = p.stem.replace("-", "_")
        if p.parent == Path("tests") and key[5:] in tests:
            selected.add(key[5:])
        elif key in ("app", "index", "dashboard_theme", "style"):
            selected.update(k for k, v in tests.items() if v.suffix == ".cjs")
        else:
            match = max((k for k in RULES if key == k or key.startswith(k + "_")),
                        key=len, default=None)
            if key in tests and not match:
                selected.add(key)
            elif match:
                selected.update(RULES[match].split())
            else:
                print("Select a test manually:", p)
        if not p.is_file():
            print("File not found:", p)
            failed = True
            continue
        if p.parent == Path("static"):
            print("Verify appearance and behavior in a browser:", p)
        if p.suffix == ".py":
            ast.parse(p.read_bytes(), filename=name)
            if ruff.is_file():
                failed |= bool(subprocess.call([str(ruff), "check", "--isolated", "--no-cache",
                                                "--select", "F821,F811,F823", "--", str(p)]))
            else:
                print("Ruff unavailable. Only the AST was checked.")
        if p.suffix in (".js", ".cjs"):
            if not shutil.which("node"):
                sys.exit("Node not found.")
            failed |= bool(subprocess.call(["node", "--check", str(p.resolve())]))
    print("Suggested tests (not run):")
    for key in sorted(selected):
        if key not in tests:
            print("Missing test:", key)
            failed = True
        elif tests[key].suffix == ".py":
            print("python3 -m unittest discover -s tests -p", tests[key].name)
        else:
            print("node", tests[key])
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
