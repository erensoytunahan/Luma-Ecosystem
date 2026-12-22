"""Install local Luma Core scheduler on macOS."""
import argparse, os, plistlib, shutil, subprocess, sys
from pathlib import Path

os.umask(0o077)
src = Path(__file__).resolve().parent
home = Path.home()
root = home / ".luma-life"
agents = home / "Library/LaunchAgents"
domain = f"gui/{os.getuid()}"
parser = argparse.ArgumentParser()
parser.add_argument("--dry-run", action="store_true")
args = parser.parse_args()


def service(label, cmd, cwd, interval, **extra):
    path = agents / (label + ".plist")
    settings = dict(Label=label, ProgramArguments=list(map(str, cmd)),
                    WorkingDirectory=str(cwd), StartInterval=interval,
                    RunAtLoad=True, Umask=63, **extra)
    if path.exists() and plistlib.loads(path.read_bytes()) == settings:
        if subprocess.run(["launchctl", "print", domain + "/" + label], stdout=subprocess.DEVNULL).returncode == 0:
            return
    if path.exists():
        subprocess.run(["launchctl", "bootout", domain, str(path)], capture_output=True)
    path.write_bytes(plistlib.dumps(settings))
    subprocess.run(["launchctl", "bootstrap", domain, str(path)], check=True)


if sys.platform != "darwin":
    sys.exit("Core zamanlayıcısı macOS gerektirir.")
print(root, "Core")
if args.dry_run:
    sys.exit(0)
for folder in [root / "bin", root / "extensions", agents]:
    folder.mkdir(parents=True, exist_ok=True)
for source, target in [
    (src / "luma-core", "luma-core"),
    (src / "luma-fikir", "luma-fikir"),
    (src.parent / "luma-life/scripts/luma_life.py", "core-board"),
]:
    dest = root / "bin" / target
    shutil.copyfile(source, dest.with_suffix(".new"))
    dest.with_suffix(".new").chmod(0o700)
    os.replace(dest.with_suffix(".new"), dest)
service("local.luma.core", [root / "bin/luma-core", "tick"], root, 1800,
        StandardErrorPath=str(root / "core-error.log"))
