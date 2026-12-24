"""Offline integration tests with disposable homes only."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class SetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.data = self.home / "local data"
        self.store = self.home / ".luma-recovery"

    def setup_cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, "-B", str(ROOT / "luma_setup.py"), *args],
                              env={**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home),
                                   "LUMA_LIFE_HOME": str(self.data)}, capture_output=True, text=True)
        self.assertEqual(proc.returncode == 0, ok, proc.stderr)
        return proc

    def test_read_only_then_fresh_and_repair(self):
        self.setup_cli("--check")
        self.assertFalse(self.data.exists())
        self.assertFalse(self.store.exists())
        self.setup_cli("all")
        (self.data / "cli_path").unlink()
        self.setup_cli("--repair")
        self.assertTrue((self.data / "cli_path").is_file())
        self.assertFalse((self.data / "profile.json").exists())
        self.setup_cli("--uninstall")
        self.assertFalse((self.data / "cli_path").exists())
        self.setup_cli("--rollback")
        self.assertTrue((self.data / "cli_path").exists())

    def test_upgrade_existing_and_rollback_retains_new_notes(self):
        self.data.mkdir()
        profile = self.data / "profile.json"
        profile.write_bytes(b'{"language":"tr","extra":true}')
        note = self.data / ".private"
        note.write_bytes(b"before")
        pointer = self.data / "cli_path"
        pointer.write_bytes(b"/old/luma-life/scripts/luma_life.py")
        if os.name != "nt":
            (self.data / "bin").mkdir()
            (self.data / "bin/luma-life").symlink_to("/old/luma-life/scripts/luma_life.py")
        self.setup_cli("codex")
        folder = self.store / json.loads((self.store / "latest.json").read_text())["folder"]
        self.assertEqual((folder / "data/.private").read_bytes(), b"before")
        note.write_bytes(b"after")
        self.setup_cli("--rollback")
        self.assertEqual(note.read_bytes(), b"after")
        self.assertEqual(profile.read_bytes(), b'{"language":"tr","extra":true}')
        self.assertEqual(pointer.read_bytes(), b"/old/luma-life/scripts/luma_life.py")

    def test_conflict_keeps_unmanaged_files(self):
        conflict = self.home / ".cursor/rules/luma-ecosystem.mdc"
        conflict.parent.mkdir(parents=True)
        conflict.write_bytes(b"mine")
        self.setup_cli("all", ok=False)
        self.assertEqual(conflict.read_bytes(), b"mine")
        self.assertFalse((self.data / "cli_path").exists())

    def test_invalid_db_and_newer_schema_block_activation(self):
        self.data.mkdir()
        path = self.data / "luma.db"
        path.write_bytes(b"invalid database")
        self.setup_cli(ok=False)
        self.assertEqual(path.read_bytes(), b"invalid database")
        path.unlink()
        db = sqlite3.connect(path)
        db.execute("PRAGMA user_version = 9999")
        db.close()
        self.setup_cli(ok=False)
        self.assertFalse((self.data / "cli_path").exists())

    def test_modified_shortcut_blocks_rollback(self):
        self.setup_cli()
        pointer = self.data / "cli_path"
        pointer.write_bytes(b"custom")
        self.setup_cli("--rollback", ok=False)
        self.assertEqual(pointer.read_bytes(), b"custom")

    @unittest.skipUnless(shutil.which("node"), "Node required for JS syntax check")
    def test_browser_script_parses(self):
        import re
        sys.path.insert(0, str(ROOT / "luma-life/scripts"))
        try:
            import luma_ui
            scripts = re.findall(r"<script[^>]*>(.*?)</script>", luma_ui.render_app_html("test"), re.S)
            self.assertTrue(scripts)
            for code in scripts:
                subprocess.run(["node", "--check"], input=code, text=True, check=True)
        finally:
            sys.path.pop(0)
