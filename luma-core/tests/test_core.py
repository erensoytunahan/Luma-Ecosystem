import sys, os, sqlite3, tempfile, unittest, subprocess, zipfile, runpy
from contextlib import closing
from pathlib import Path

core = Path(__file__).resolve().parents[1] / "luma-core"


class TestCore(unittest.TestCase):
    def test_route(self):
        model = runpy.run_path(str(core))["model"]
        for q in (0, None):
            self.assertEqual(model({"pct": q}), "Codex")
        self.assertEqual(model({"pct": 20}), "gemini-helium-high")

    def test_restore(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            with closing(sqlite3.connect(root / "luma.db")) as db:
                db.execute("create table a (id integer)")
            (root / "extensions").mkdir()
            (root / "extensions/test.md").write_text("örnek")
            (root / "extensions/cookies.json").write_text("exclude")
            try:
                (root / "extensions/link").symlink_to(root / "extensions/cookies.json")
            except OSError as exc:
                if getattr(exc, "winerror", None) == 1314:
                    self.skipTest("Windows symlink privilege unavailable")
                raise

            def call(*args):
                return subprocess.run(
                    [sys.executable, core, *args],
                    env=dict(os.environ, LUMA_LIFE_HOME=t),
                    capture_output=True,
                ).returncode

            self.assertEqual(call("backup", "--dry-run"), 0)
            self.assertFalse((root / "backups").exists())
            self.assertEqual(call("backup"), 0)
            day = next((root / "backups/core").glob("*.zip")).stem
            dest = root / "copy"
            self.assertEqual(call("restore", day, dest), 0)
            self.assertNotEqual(call("restore", day, dest), 0)
            self.assertEqual((dest / "extensions/test.md").read_text(), "örnek")
            self.assertFalse((dest / "extensions/link").exists())
            self.assertFalse((dest / "extensions/cookies.json").exists())

    def test_restore_blocks_zip_slip(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            store = root / "backups/core"
            store.mkdir(parents=True)
            bad_zip = store / "2026-12-22.zip"
            with zipfile.ZipFile(bad_zip, "w") as z:
                z.writestr("../escape.txt", "boom")
            dest = root / "out"
            rc = subprocess.run(
                [sys.executable, core, "restore", "2026-12-22", dest],
                env=dict(os.environ, LUMA_LIFE_HOME=t),
                capture_output=True,
            ).returncode
            self.assertNotEqual(rc, 0)
            self.assertFalse((root / "escape.txt").exists())
            self.assertFalse(dest.exists())
