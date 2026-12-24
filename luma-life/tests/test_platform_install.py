"""Exercise installer backends on disposable data, including the native launcher."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class PlatformInstall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Luma QA ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.data = self.home / "My data"
        self.data.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        LUMA_LIFE_HOME=str(self.data), PYTHONDONTWRITEBYTECODE="1")
        (self.home / ".codex").mkdir()
        self.profile = self.data / "profile.json"
        self.profile.write_text(json.dumps({"language": "tr", "currency": "EUR"}), encoding="utf8")
        self.skill = self.home / ".agents/skills/luma-code"

    def run_local(self, *cmd):
        result = subprocess.run(cmd, cwd=ROOT, env=self.env, text=True, capture_output=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_native_installer(self):
        if os.name == "nt":
            self.run_local("powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                           "-File", str(ROOT / "install.ps1"), "-Targets", "codex")
        else:
            self.run_local("bash", "install.sh", "codex")
        self.assertTrue((self.skill / "SKILL.md").is_file())
        self.run_local(sys.executable, "doctor.py")
        cli = [sys.executable, "luma-life/scripts/luma_life.py"]
        self.assertIn("Task added", self.run_local(*cli, "task", "add", "Sample task"))
        self.assertIn("Daily Brief", self.run_local(*cli, "brief"))
        self.run_local(sys.executable, "luma_update.py", "--rollback")
        self.assertFalse(self.skill.exists())
        self.assertIn("Sample task", self.run_local(*cli, "task", "list"))
        self.assertEqual(json.loads(self.profile.read_text())["language"], "tr")

    def exercise_backend(self, windows):
        spec = importlib.util.spec_from_file_location("setup_under_test", ROOT / "luma_setup.py")
        setup = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, self.env):
            spec.loader.exec_module(setup)
            self.assertEqual(setup.HOME, self.home)
            setup.WINDOWS = windows
            def invoke(*args):
                with patch.object(sys, "argv", ["luma_setup.py", *args]):
                    setup.main()
            invoke("all")
            original = self.profile.read_bytes()
            self.assertEqual(self.skill.is_symlink(), not windows)
            if windows:
                self.assertTrue((self.skill / ".luma-managed").is_file())
                (self.skill / "SKILL.md").unlink()
            else:
                self.skill.unlink()
            invoke("--repair")
            self.assertTrue((self.skill / "SKILL.md").is_file())
            invoke("--uninstall")
            self.assertFalse(self.skill.exists())
            invoke("--rollback")
            self.assertTrue((self.skill / "SKILL.md").is_file())
            self.assertEqual(original, self.profile.read_bytes())

    def test_windows_copy_backend(self):
        self.exercise_backend(True)

    @unittest.skipIf(os.name == "nt", "POSIX symlinks")
    def test_posix_link_backend(self):
        self.exercise_backend(False)
