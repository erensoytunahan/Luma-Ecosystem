"""Offline installation and reversible migration for Luma 3.7."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

WINDOWS = os.name == "nt"
ROOT = Path(__file__).resolve().parent
HOME = Path.home().resolve()
STATE = Path(os.environ.get("LUMA_LIFE_HOME") or HOME / ".luma-life").expanduser().absolute()
STORE = HOME / ".luma-recovery"
MODULES = ("luma-life", "luma-web", "luma-build", "luma-desk")
TOOLS = {"codex": ".agents/skills", "claude": ".claude/skills",
         "windsurf": ".codeium/windsurf/skills", "antigravity": ".gemini/config/plugins",
         "cursor": ".cursor/rules"}
POINTERS = {"cli_path": "luma-life/scripts/luma_life.py",
            "files_cli_path": "luma-desk/scripts/luma_files.py",
            "gate_cli_path": "luma-build/scripts/luma_gate.py",
            "mcp_server_path": "luma-life/scripts/luma_mcp.py"}


BIN = {"luma-life": POINTERS["cli_path"], "luma-files": POINTERS["files_cli_path"],
       "luma-gate": POINTERS["gate_cli_path"], "luma-mcp": POINTERS["mcp_server_path"],
       "luma-suite": "luma-build/scripts/luma-suite", "suite.py": "luma-build/scripts/suite.py",
       "luma-update": "luma_update.py"}


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def fingerprint(path):
    if linked(path):
        return "link:" + os.readlink(path)
    if path.is_dir():
        return {p.name: fingerprint(p) for p in path.iterdir()}
    if not path.exists():
        return None
    ensure(path.is_file(), "Close Luma and remove special files from the data directory.")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def preflight():
    ensure(sys.version_info >= (3, 10), "Install Python 3.10 or newer from python.org.")
    import sqlite3
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE VIRTUAL TABLE probe USING fts5(text)")
    except sqlite3.Error:
        raise ValueError("Use Python with SQLite FTS5 support.")
    finally:
        db.close()
    ensure(not linked(STORE) and not linked(STATE), "Use real folders for data and recovery.")
    custom = os.environ.get("LUMA_LIFE_HOME")
    ensure(not custom or Path(custom).expanduser().is_absolute(), "Set LUMA_LIFE_HOME to an absolute path.")
    data = STATE.resolve()
    ensure(data != HOME and not data.is_relative_to(ROOT) and not STORE.resolve().is_relative_to(data)
           and not data.is_relative_to(STORE.resolve()) and not ROOT.is_relative_to(data),
           "Choose a separate LUMA_LIFE_HOME directory.")
    ensure(not STATE.exists() or STATE.is_dir(), "The data path must be a folder.")
    for item in BIN.values():
        ensure((ROOT / item).is_file(), "Incomplete package. Extract the full release again.")
    for mod in MODULES:
        ensure(json.loads((ROOT / mod / "plugin.json").read_text(encoding="utf8"))["version"].startswith("3.7."),
               "Mixed release files. Extract a clean release.")
    result = subprocess.run([sys.executable, "-B", str(ROOT / "doctor.py"), "--package-only"],
                            capture_output=True)
    ensure(result.returncode == 0, "Package check failed. Run doctor.py --package-only for details.")
    ensure(not linked(STATE / "bin"), "Use a real bin directory inside your data folder.")
    ensure(not linked(STATE / "profile.json"), "Use a local profile file.")
    if (STATE / "profile.json").exists():
        ensure(isinstance(json.loads((STATE / "profile.json").read_text(encoding="utf8")), dict),
               "Check profile.json before installing.")


def backup(folder):
    import sqlite3
    dest = folder / "data"
    before = fingerprint(STATE)
    if before is None:
        dest.mkdir()
        return
    ensure(not linked(STATE / "bin") and not any(linked(p) for p in STATE.glob("luma.db*")),
           "Check database and bin links before migrating.")
    # Preserve links themselves. Never follow links into unrelated directories.
    total = sum(p.stat().st_size for p in STATE.rglob("*") if not linked(p) and p.is_file())
    ensure(shutil.disk_usage(folder).free > total + 1024**2, "Free more space for the recovery copy.")
    shutil.copytree(STATE, dest, symlinks=True)
    ensure(before == fingerprint(dest) == fingerprint(STATE), "Data changed. Close Luma and try again.")
    # Let SQLite replay WAL files only in a disposable copy.
    if (dest / "luma.db").exists():
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            for p in dest.glob("luma.db*"):
                shutil.copy2(p, tmp)
            probe = subprocess.run([sys.executable, "-B", "-c",
                "import luma_memory as m; c=m.get_conn(); "
                "v=c.execute('pragma user_version').fetchone()[0]; c.close(); "
                "raise SystemExit(int(v != m.SCHEMA_VERSION))"],
                cwd=ROOT / "luma-life/scripts", env={**os.environ, "LUMA_LIFE_HOME": tmp},
                capture_output=True)
            ensure(probe.returncode == 0, "Database migration rehearsal failed. Keep your current version.")
            db = sqlite3.connect(str(Path(tmp) / "luma.db"))
            try:
                ensure(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "Database needs repair.")
            except sqlite3.Error:
                raise ValueError("Database check failed. Keep the old installation and check luma.db.")
            finally:
                db.close()
    (folder / "checksums.json").write_text(json.dumps(before), encoding="utf8")


def targets(names):
    if "all" in names:
        return list(TOOLS)
    if not names or "auto" in names:
        return [k for k, v in TOOLS.items() if (HOME / v.split("/")[0]).is_dir()
                or (k == "codex" and (HOME / ".codex").is_dir())]
    return list(dict.fromkeys(names))


def entries(names):
    for name in names:
        base = HOME / TOOLS[name]
        ensure(base.resolve().is_relative_to(HOME) and not base.resolve().is_relative_to(STATE.resolve()),
               "Check the location of your AI tool folders.")
        if name == "cursor":
            yield base / "luma-ecosystem.mdc", (
                "---\ndescription: Luma Ecosystem\nalwaysApply: true\n---\n"
                f"# luma-managed: {ROOT}\nFollow {ROOT / 'AGENTS.md'} and use skills under {ROOT}/luma-*/skills.\n")
        elif name == "antigravity":
            for mod in MODULES:
                yield base / mod, ROOT / mod
        else:
            for mod in (*MODULES, "github") if name == "codex" else MODULES:
                for skill in sorted((ROOT / mod).glob("skills/*/SKILL.md")):
                    yield base / skill.parent.name, skill.parent
    if not WINDOWS:
        for key, value in BIN.items():
            yield STATE / "bin" / key, ROOT / value
    for key, value in POINTERS.items():
        yield STATE / key, str(ROOT / value) + "\n"


def owned(path):
    if not os.path.lexists(path):
        return True
    if path.parent == STATE / "bin":
        return linked(path) and Path(os.readlink(path)).as_posix().endswith("/" + BIN[path.name])
    if path.parent == STATE:
        return path.is_file() and not linked(path) and path.read_text(encoding="utf-8-sig").strip().endswith(Path(POINTERS[path.name]).name)
    if path.name.endswith(".mdc"):
        return not linked(path) and path.is_file() and "# luma-managed:" in path.read_text(encoding="utf-8-sig")
    if linked(path):
        old = Path(os.readlink(path))
    else:
        marker = path / ".luma-managed"
        if not marker.is_file():
            return False
        old = Path(marker.read_text(encoding="utf-8-sig").strip())
    return old.name == path.name and (old.name in MODULES or
        (old.parent.name == "skills" and old.parent.parent.name in (*MODULES, "github")))


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj), encoding="utf8")
    tmp.replace(path)


def swap(path, old):
    if os.path.lexists(path):
        path.rename(old)


def matches(path, value):
    if not os.path.lexists(path):
        return False
    if isinstance(value, str):
        if not path.is_file() or linked(path):
            return False
        content = path.read_text(encoding="utf-8-sig").strip()
        return content == value.strip() or (path.name.endswith(".mdc") and
                f"# luma-managed: {ROOT}" in content.splitlines())
    if linked(path):
        return path.resolve() == value.resolve()
    marker = path / ".luma-managed"
    return marker.is_file() and marker.read_text(encoding="utf-8-sig").strip() == str(value)


def apply(names, folder, undo, uninstall=False):
    journal = folder / "changes.json"
    changes = []
    previous = json.loads(undo.read_text(encoding="utf8")) if undo else []
    plan = list(entries(names))
    if uninstall:
        remaining = [n for n in TOOLS if n not in names]
        keep_paths = any(matches(p, v) for p, v in entries(remaining) if not p.is_relative_to(STATE))
        plan = [(p, v) for p, v in plan if (not p.is_relative_to(STATE) or not keep_paths) and matches(p, v)]
        ensure(plan, "No matching installation found.")
    if undo:
        mapping = {str(p): p for p, _ in plan}
        plan = []
        for index, row in enumerate(previous):
            path = mapping[row["path"]]
            ensure(fingerprint(path) == row["after"], "An installed file changed. Review it before rollback.")
            source = undo.parent / str(index)
            ensure(fingerprint(source) == row["before"], "Previous installation files changed. Check recovery.")
            plan.append((path, source))
    else:
        for path, _ in plan:
            ensure(owned(path), f"Unmanaged file at {path}. Move it safely before retrying.")
    try:
        for index, (path, value) in enumerate(plan):
            path.parent.mkdir(parents=True, exist_ok=True)
            old = folder / str(index)
            ensure(not os.path.lexists(old), "Recovery path already exists.")
            before = fingerprint(path)
            if before is not None:
                ensure(path.parent.stat().st_dev == folder.stat().st_dev,
                       "Keep installed shortcuts and recovery on the same drive for rollback.")
            save(journal, changes + [dict(path=str(path), before=before, pending=True)])
            swap(path, old)
            changes.append(dict(path=str(path), before=before))
            if undo:
                swap(value, path)
            elif uninstall:
                pass
            elif isinstance(value, str):
                path.write_text(value, encoding="utf8")
            elif WINDOWS:
                shutil.copytree(value, path, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                (path / ".luma-managed").write_text(str(value), encoding="utf8")
            else:
                path.symlink_to(value, target_is_directory=True)
            if not undo and not uninstall:
                ensure(matches(path, value), "Shortcut verification failed.")
            changes[-1]["after"] = fingerprint(path)
            save(journal, changes)
        save(STORE / "latest.json", dict(folder=folder.name, names=names, state=str(STATE)))
    except BaseException:
        for index in reversed(range(len(changes))):
            path, value = plan[index]
            swap(path, value if undo else folder / f"failed-{index}")
            swap(folder / str(index), path)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Tools: auto, all, codex, claude, windsurf, cursor, antigravity")
    parser.add_argument("tools", nargs="*", metavar="TOOL")
    group = parser.add_mutually_exclusive_group()
    for option in ("check", "repair", "rollback", "uninstall"):
        group.add_argument("--" + option, action="store_true")
    args = parser.parse_args()
    ensure(set(args.tools) <= set(TOOLS) | {"all", "auto"}, "Unknown tool. Use auto, all or a supported tool.")
    preflight()
    names = targets(args.tools or (["all"] if args.uninstall else []))
    latest = STORE / "latest.json"
    undo = None
    if args.rollback or (args.repair and not args.tools and latest.exists()):
        ensure(latest.is_file(), "No previous setup found. Run setup first.")
        info = json.loads(latest.read_text(encoding="utf8"))
        ensure(isinstance(info, dict) and isinstance(info.get("folder"), str)
               and info["folder"].startswith("setup-") and Path(info["folder"]).name == info["folder"]
               and not linked(STORE / info["folder"]) and set(info["names"]) <= set(TOOLS),
               "Check the recovery index before continuing.")
        ensure(info["state"] == str(STATE), "Use the same LUMA_LIFE_HOME as the last setup.")
        names = info["names"]
        if args.rollback:
            undo = STORE / info["folder"] / "changes.json"
    print("Data:", STATE, "\nTools:", ", ".join(names) or "standalone")
    if args.check:
        for path, _ in entries(names):
            ensure(owned(path), f"Unmanaged file at {path}. Move it safely before retrying.")
        print("Package and prerequisites OK. No changes made.")
        return
    STORE.mkdir(mode=0o700, exist_ok=True)
    lock = STORE / "setup.lock"
    ensure(not lock.exists(), "Setup is already running. Check the recovery folder if interrupted.")
    lock.mkdir()
    try:
        folder = Path(tempfile.mkdtemp(prefix="setup-", dir=STORE))
        backup(folder)
        print("Verified recovery copy:", folder)
        apply(names, folder, undo, args.uninstall)
    finally:
        lock.rmdir()
    if args.uninstall:
        print("Removed matching shortcuts. Personal data retained.")
        return
    print("Previous links restored. Personal data retained." if undo else
          "Luma is ready. Open Luma-Start to start. Restart your AI tools.")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (KeyError, TypeError, json.JSONDecodeError, UnicodeError):
        sys.exit("Invalid settings. Check your profile and recovery files before retrying.")
    except ImportError:
        sys.exit("Install a full Python distribution with SQLite support.")
    except (ValueError, OSError, shutil.Error) as error:
        sys.exit(f"Setup stopped. {error}")
