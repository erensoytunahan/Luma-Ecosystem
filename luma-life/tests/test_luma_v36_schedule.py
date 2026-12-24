"""Tests for Luma Ecosystem v3.6.0: weekly R&D scheduler, qwen_mcp hygiene, and version sync."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import plistlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import luma_life  # noqa: E402
import luma_schedule  # noqa: E402


class LumaV36ScheduleTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.home = self.root / "luma-home"
        self.launch_dir = self.root / "LaunchAgents"
        self.old_env = os.environ.get("LUMA_LIFE_HOME")
        os.environ["LUMA_LIFE_HOME"] = str(self.home)

    def tearDown(self) -> None:
        if self.old_env is None:
            os.environ.pop("LUMA_LIFE_HOME", None)
        else:
            os.environ["LUMA_LIFE_HOME"] = self.old_env
        self._tmp.cleanup()

    def test_macos_launchd_lifecycle_and_report_only_invariant(self) -> None:
        res = luma_schedule.enable_schedule(
            weekday="sun",
            hour=20,
            minute=15,
            project="demo-app",
            platform_override="darwin",
            launch_dir=self.launch_dir,
        )
        self.assertTrue(res["ok"])
        plist_file = self.launch_dir / f"{luma_schedule.LAUNCHD_LABEL}.plist"
        self.assertTrue(plist_file.is_file())
        parsed = plistlib.loads(plist_file.read_bytes())
        self.assertEqual(parsed["Label"], luma_schedule.LAUNCHD_LABEL)
        self.assertEqual(parsed["StartCalendarInterval"], {"Weekday": 0, "Hour": 20, "Minute": 15})
        self.assertIn("pulse", parsed["ProgramArguments"])
        self.assertIn("weekly", parsed["ProgramArguments"])
        self.assertNotIn("--auto-apply", parsed["ProgramArguments"])

        st = luma_schedule.schedule_status(platform_override="darwin", launch_dir=self.launch_dir)
        self.assertTrue(st["enabled"])
        self.assertTrue(st["artifact_exists"])
        self.assertEqual(st["mode"], "report-only")

        dis = luma_schedule.disable_schedule(platform_override="darwin", launch_dir=self.launch_dir)
        self.assertTrue(dis["ok"])
        self.assertFalse(plist_file.exists())

    def test_linux_cron_and_windows_schtasks_dry_run(self) -> None:
        lx = luma_schedule.enable_schedule(
            weekday="mon",
            hour=9,
            minute=30,
            project="notes",
            dry_run=True,
            platform_override="linux",
        )
        self.assertTrue(lx["ok"])
        self.assertTrue(lx["preview"].startswith("30 9 * * 1 "))
        self.assertIn(luma_schedule.CRON_MARKER, lx["preview"])
        self.assertNotIn("--auto-apply", lx["preview"])

        wn = luma_schedule.enable_schedule(
            weekday="fri",
            hour=18,
            minute=0,
            project="notes",
            dry_run=True,
            platform_override="win32",
        )
        self.assertTrue(wn["ok"])
        self.assertIn("schtasks", wn["preview"])
        self.assertIn("/D FRI", wn["preview"])
        self.assertNotIn("--auto-apply", wn["preview"])

    def test_linux_crontab_read_error_refuses_overwrite(self) -> None:
        from unittest import mock

        err_proc = mock.Mock(returncode=2, stdout="", stderr="permission denied")
        with mock.patch("subprocess.run", return_value=err_proc) as m_run:
            res = luma_schedule.enable_schedule(
                weekday="sun",
                hour=20,
                minute=0,
                dry_run=False,
                platform_override="linux",
            )
            self.assertFalse(res["ok"])
            self.assertEqual(m_run.call_count, 1)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            luma_schedule.build_schedule_plan(project="; rm -rf /")
        with self.assertRaises(ValueError):
            luma_schedule.build_schedule_plan(weekday="funday")
        with self.assertRaises(ValueError):
            luma_schedule.build_schedule_plan(hour=24)
        with self.assertRaises(ValueError):
            luma_schedule.build_schedule_plan(minute=60)

    def test_cli_schedule_dry_run_and_status(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = luma_life.main(["schedule", "enable", "--day", "sun", "--hour", "20", "--dry-run", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertTrue(data["ok"])
        self.assertFalse(data["auto_apply"])

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = luma_life.main(["schedule", "status", "--json"])
        self.assertEqual(rc2, 0)
        st = json.loads(buf2.getvalue())
        self.assertEqual(st["mode"], "report-only")

    def test_qwen_mcp_importable_and_plugin_versions_synced(self) -> None:
        qwen_path = ROOT_DIR / "luma-core" / "qwen_mcp.py"
        spec = importlib.util.spec_from_file_location("qwen_mcp_test", str(qwen_path))
        mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)
        init_res = mod.dispatch("initialize", {})
        expected_version = init_res["serverInfo"]["version"]
        self.assertTrue(expected_version.startswith("3.7."))
        tools_res = mod.dispatch("tools/list", {})
        self.assertEqual(tools_res["tools"][0]["name"], "ask_qwen")

        for mod_name in ("luma-life", "luma-build", "luma-desk", "luma-web"):
            pj = json.loads((ROOT_DIR / mod_name / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(pj["version"], expected_version, f"{mod_name}/plugin.json version mismatch")


if __name__ == "__main__":
    unittest.main()
