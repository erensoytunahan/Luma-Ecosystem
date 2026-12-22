import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS_DIR = ROOT / "luma-life" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import luma_evolve  # noqa: E402
import luma_life  # noqa: E402
import luma_profile  # noqa: E402


class TestLumaAdaptAndEvolve(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._old_home = os.environ.get("LUMA_LIFE_HOME")
        os.environ["LUMA_LIFE_HOME"] = self._tmp.name

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("LUMA_LIFE_HOME", None)
        else:
            os.environ["LUMA_LIFE_HOME"] = self._old_home
        self._tmp.cleanup()

    def run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            code = luma_life.main(argv)
        return code, out_buf.getvalue(), err_buf.getvalue()

    def test_profile_lifecycle_and_dashboard_english(self) -> None:
        code, out, _ = self.run_cli([
            "init", "--non-interactive",
            "--name", "Apogee",
            "--lang", "en",
            "--level", "learner",
            "--domain", "biochemistry",
            "--tone", "concise",
            "--currency", "USD",
        ])
        self.assertEqual(code, 0)
        self.assertIn("Profile saved", out)
        self.assertIn("biochemistry", out)

        code, out, _ = self.run_cli(["profile", "set", "domain", "game-dev"])
        self.assertEqual(code, 0)
        code, out, _ = self.run_cli(["profile", "learn", "Prefer short tables over long prose"])
        self.assertEqual(code, 0)
        code, out, _ = self.run_cli(["profile", "show"])
        self.assertEqual(code, 0)
        self.assertIn("game-dev", out)
        self.assertIn("Prefer short tables", out)

        code, out, _ = self.run_cli(["dashboard", "--no-open"])
        self.assertEqual(code, 0)
        self.assertIn("Personal dashboard created", out)
        page = (Path(self._tmp.name) / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("Luma Life — Personal Dashboard", page)
        self.assertIn("way_of_avci", page)
        self.assertIn("origin-toast", page)
        self.assertIn("target = 'avci'", page)
        self.assertIn("Upgrade Inbox", page)
        self.assertIn("Content-Security-Policy", page)
        self.assertIn("navigator.clipboard", page)

        code, _, _ = self.run_cli(["profile", "reset"])
        self.assertEqual(code, 0)
        self.assertFalse(luma_profile.profile_exists())

    def test_evolve_propose_apply_rollback_and_slug_guard(self) -> None:
        with self.assertRaises(ValueError):
            luma_evolve.validate_slug("../perigee")
        with self.assertRaises(ValueError):
            luma_evolve.validate_id("../zenith")

        prop = luma_evolve.propose_upgrade(
            title="Perigee Lab Checklist",
            domain="biochemistry",
            kind="skill",
            summary="Structured checklist for assay verification.",
            rationale="Matches user domain",
            body="# Perigee Lab Checklist\n\n1. Verify sample IDs.\n",
            slug="perigee-lab-checklist",
        )
        self.assertEqual(prop["status"], "pending")

        inbox = luma_evolve.list_inbox(status="pending")
        self.assertEqual(len(inbox), 1)
        self.assertEqual(inbox[0]["id"], prop["id"])

        applied = luma_evolve.apply_proposal(prop["id"])
        target = Path(applied["target"])
        self.assertTrue(target.is_file())
        self.assertIn("name: perigee-lab-checklist", target.read_text(encoding="utf-8"))
        self.assertEqual(luma_evolve.load_proposal(prop["id"])["status"], "applied")

        snap_id = applied["snapshot"]["id"]
        rb = luma_evolve.rollback_snapshot(snap_id)
        self.assertEqual(rb["snapshot_id"], snap_id)
        self.assertFalse(target.exists())

    def test_evolve_cli_reject(self) -> None:
        code, out, _ = self.run_cli([
            "evolve", "propose",
            "--title", "Zenith Digest",
            "--domain", "journalism",
            "--kind", "template",
            "--summary", "Quick fact-check note template",
            "--body", "# Zenith Digest\n- Source:\n- Verified:\n",
        ])
        self.assertEqual(code, 0)
        prop_id = out.strip().split()[-1]

        code, out, _ = self.run_cli(["evolve", "inbox"])
        self.assertEqual(code, 0)
        self.assertIn("Zenith Digest", out)

        code, out, _ = self.run_cli(["evolve", "reject", prop_id])
        self.assertEqual(code, 0)
        self.assertIn("Rejected", out)

    def test_hidden_origin_flags(self) -> None:
        code, out, _ = self.run_cli(["--origin"])
        self.assertEqual(code, 0)
        self.assertIn("way_of_avci", out)
        self.assertIn("avci (avcomr)", out)
        self.assertIn("Orbit", out)
        self.assertIn("A gift for all beloved users.", out)
        self.assertIn("avci was here.", out)

        res = subprocess.run(
            [sys.executable, str(ROOT / "doctor.py"), "--origin"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("way_of_avci", res.stdout)
        self.assertIn("avci (avcomr)", res.stdout)

    def test_updater_dry_run(self) -> None:
        res = subprocess.run(
            [sys.executable, str(ROOT / "luma_update.py"), "--dry-run"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("Luma Updater", res.stdout)
        self.assertIn("way_of_avci", res.stdout)

    def test_cli_backup_and_restore(self) -> None:
        self.run_cli(["init", "--non-interactive", "--name", "Equinox", "--lang", "en", "--domain", "software"])
        self.run_cli(["task", "add", "Keep this task"])
        backup_zip = Path(self._tmp.name) / "manual-backup.zip"

        code, out, _ = self.run_cli(["backup", "--output", str(backup_zip)])
        self.assertEqual(code, 0)
        self.assertIn("Backup saved", out)
        self.assertTrue(backup_zip.is_file())

        # Mutate state after backup
        self.run_cli(["profile", "set", "name", "Changed"])
        self.run_cli(["task", "add", "Temporary task"])

        code, out, _ = self.run_cli(["restore", str(backup_zip)])
        self.assertEqual(code, 0)
        self.assertIn("Restored backup", out)
        self.assertEqual(luma_profile.load_profile()["name"], "Equinox")
        _, tasks_out, _ = self.run_cli(["task", "list"])
        self.assertIn("Keep this task", tasks_out)
        self.assertNotIn("Temporary task", tasks_out)


if __name__ == "__main__":
    unittest.main()
