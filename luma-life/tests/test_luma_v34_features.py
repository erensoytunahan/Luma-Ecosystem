#!/usr/bin/env python3
"""Tests for Luma v3.4.0: pulse_open, smart WikiLink suggestions, unified vault search, and onboarding wizard."""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import luma_memory  # noqa: E402
import luma_plans  # noqa: E402
import luma_profile  # noqa: E402
import luma_server  # noqa: E402
import luma_vault  # noqa: E402


class TestLumaV34Features(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._ai_tmp = tempfile.TemporaryDirectory()
        self._old_home = os.environ.get("LUMA_LIFE_HOME")
        self._old_ai = os.environ.get("LUMA_AI_HOME")
        os.environ["LUMA_LIFE_HOME"] = self._tmp.name
        os.environ["LUMA_AI_HOME"] = self._ai_tmp.name

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("LUMA_LIFE_HOME", None)
        else:
            os.environ["LUMA_LIFE_HOME"] = self._old_home
        if self._old_ai is None:
            os.environ.pop("LUMA_AI_HOME", None)
        else:
            os.environ["LUMA_AI_HOME"] = self._old_ai
        self._tmp.cleanup()
        self._ai_tmp.cleanup()

    def test_pulse_open_builds_compact_eco_prompt(self) -> None:
        yesterday = (dt.date.today() - dt.timedelta(days=1)).isoformat()
        conn = luma_memory.get_conn()
        try:
            conn.execute(
                "INSERT INTO tasks (title, due_date, priority, done, created_at, project) VALUES (?, ?, 'normal', 0, ?, ?)",
                ("Overdue zenith check", yesterday, f"{yesterday}T08:00:00", "zenith"),
            )
            conn.execute(
                "INSERT INTO tasks (title, due_date, priority, done, created_at, project) VALUES (?, '', 'high', 0, ?, ?)",
                ("High priority task", f"{yesterday}T09:00:00", "zenith"),
            )
            conn.commit()
        finally:
            conn.close()

        luma_vault.create_handoff(
            title="Zenith Evening Close",
            project="zenith",
            next_steps="Verify sensor drift",
            blockers="Waiting on calibration log",
        )
        luma_memory.store_memory(
            title="Cache reset gotcha",
            content="Always clear temp index before re-running.",
            kind="anti_loop",
            project="zenith",
        )
        luma_plans.create_plan(title="Zenith Plan", project="zenith", kind="prd", with_defaults=True)

        res = luma_vault.pulse_open(project="zenith", profile={"language": "en"})
        self.assertEqual(res["latest_handoff"]["title"], "Zenith Evening Close")
        self.assertEqual(res["top_tasks"][0]["title"], "Overdue zenith check")
        self.assertEqual(len(res["anti_loops"]), 1)
        self.assertEqual(len(res["next_milestones"]), 1)
        prompt = res["eco_prompt"]
        self.assertIn("Zenith Evening Close", prompt)
        self.assertIn("Overdue zenith check", prompt)
        self.assertIn("Cache reset gotcha", prompt)
        self.assertIn("Verify sensor drift", prompt)

    def test_suggest_wikilinks_skips_linked_and_excluded(self) -> None:
        luma_vault.upsert_vault_note(title="Ecliptic Map", body="Overview note", project="ecliptic")
        luma_vault.upsert_vault_note(title="Nadir Guide", body="Deep guide", project="ecliptic")
        luma_vault.upsert_vault_note(title="Current Draft", body="Self note", project="ecliptic")

        suggestions = luma_vault.suggest_wikilinks(
            "Review Ecliptic Map together with [[Nadir Guide]] and Current Draft.",
            exclude_slug="current-draft",
        )
        titles = {s["title"] for s in suggestions}
        self.assertIn("Ecliptic Map", titles)
        self.assertNotIn("Nadir Guide", titles)
        self.assertNotIn("Current Draft", titles)

    def test_mcp_pulse_open_stdio(self) -> None:
        mcp_script = SCRIPTS_DIR / "luma_mcp.py"
        env = os.environ.copy()
        env["LUMA_LIFE_HOME"] = self._tmp.name
        env["LUMA_AI_HOME"] = self._ai_tmp.name

        reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "luma_pulse_open", "arguments": {"project": "zenith"}},
            },
        ]
        proc = subprocess.run(
            [sys.executable, str(mcp_script)],
            input="\n".join(json.dumps(r) for r in reqs) + "\n",
            capture_output=True,
            text=True,
            env=env,
            timeout=10,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        lines = [json.loads(ln) for ln in proc.stdout.strip().splitlines() if ln.strip()]
        self.assertTrue(lines[0]["result"]["serverInfo"]["version"].startswith("3."))
        self.assertFalse(lines[1]["result"]["isError"])
        payload = json.loads(lines[1]["result"]["content"][0]["text"])
        self.assertIn("eco_prompt", payload)

    def test_server_v34_endpoints(self) -> None:
        luma_vault.upsert_vault_note(
            title="Launch Notes",
            body="Contains telemetry checklist for zenith.",
            project="zenith",
        )

        server, base_url, csrf = luma_server.create_server(port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            # Unauthorized GET /api/pulse/open -> 403
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"{base_url}/api/pulse/open?project=zenith", timeout=5)
            ctx.exception.close()
            self.assertEqual(ctx.exception.code, 403)

            # Authorized GET /api/pulse/open -> 200
            req = urllib.request.Request(
                f"{base_url}/api/pulse/open?project=zenith",
                headers={"X-Luma-Token": csrf},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                pdata = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(pdata["ok"])
            self.assertIn("eco_prompt", pdata)

            # Unified search includes vault_notes
            sreq = urllib.request.Request(
                f"{base_url}/api/search?q=telemetry&project=zenith",
                headers={"X-Luma-Token": csrf},
            )
            with urllib.request.urlopen(sreq, timeout=5) as resp:
                sdata = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(len(sdata["vault_notes"]), 1)
            self.assertEqual(sdata["vault_notes"][0]["title"], "Launch Notes")

            # Suggest links endpoint
            lreq = urllib.request.Request(
                f"{base_url}/api/vault/suggest-links",
                data=json.dumps({"text": "Please check Launch Notes today."}).encode("utf-8"),
                headers={"X-Luma-Token": csrf, "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(lreq, timeout=5) as resp:
                ldata = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(ldata["ok"])
            self.assertEqual(ldata["suggestions"][0]["wikilink"], "[[Launch Notes]]")

            # First-run onboarding endpoint
            oreq = urllib.request.Request(
                f"{base_url}/api/onboarding/complete",
                data=json.dumps({
                    "name": "Explorer",
                    "language": "en",
                    "domain": "game-dev",
                    "skill_level": "beginner",
                    "budget_mode": "eco",
                }).encode("utf-8"),
                headers={"X-Luma-Token": csrf, "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(oreq, timeout=5) as resp:
                odata = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(odata["ok"])
            self.assertTrue(luma_profile.profile_exists())
            self.assertIsNotNone(odata["starter_plan"])
            self.assertGreaterEqual(odata["created_proposals"], 1)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
