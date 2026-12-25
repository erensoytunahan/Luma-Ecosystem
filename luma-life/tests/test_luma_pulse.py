#!/usr/bin/env python3
"""Tests for Luma Pulse (one-click session close), closed-loop Evolve, and clickable Vault endpoints."""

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

import luma_evolve  # noqa: E402
import luma_memory  # noqa: E402
import luma_plans  # noqa: E402
import luma_profile  # noqa: E402
import luma_server  # noqa: E402
import luma_vault  # noqa: E402


class TestLumaPulseAndClosedLoop(unittest.TestCase):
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

    def test_pulse_close_aggregates_context_into_handoff_and_vault(self) -> None:
        today = dt.date.today().isoformat()
        conn = luma_memory.get_conn()
        try:
            conn.execute(
                "INSERT INTO tasks (title, done, created_at, completed_at, project) VALUES (?, 1, ?, ?, ?)",
                ("Calibrate periapsis burn", today, f"{today}T09:00:00", "periapsis"),
            )
            conn.execute(
                """
                INSERT INTO gate_receipts (
                    project, root_path, policy_version, verdict, score, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                ("periapsis", self._tmp.name, "1.0", "PASS", 100, f"{today}T09:30:00"),
            )
            conn.commit()
        finally:
            conn.close()

        luma_memory.store_memory(
            title="Launch timing decision",
            content="Keep delta-v reserve above 12 percent.",
            kind="decision",
            project="periapsis",
        )
        plan = luma_plans.create_plan(
            title="Periapsis Launch Plan",
            project="periapsis",
            kind="prd",
            with_defaults=True,
        )

        res = luma_vault.pulse_close(project="periapsis", blockers="Awaiting telemetry")
        ho = res["handoff"]
        self.assertEqual(ho["project"], "periapsis")
        self.assertIn("Calibrate periapsis burn", ho["done_summary"])
        self.assertIn(plan["title"], ho["done_summary"])
        self.assertIn("Launch timing decision", ho["decisions"])
        self.assertIn("PASS (score=100/100)", ho["decisions"])
        self.assertEqual(ho["blockers"], "Awaiting telemetry")
        self.assertTrue(res["vault_note"]["rel_path"].startswith("handoffs/"))
        self.assertGreaterEqual(res["synced_plans"]["synced_count"], 1)
        self.assertEqual(res["summary_counts"]["completed_tasks"], 1)
        self.assertEqual(res["summary_counts"]["active_plans"], 1)
        self.assertTrue(res["summary_counts"]["has_gate_receipt"])

        bs = luma_memory.bootstrap_context(project="periapsis")
        self.assertEqual(bs["latest_handoff"]["id"], ho["id"])

    def test_closed_loop_preview_and_idempotent_propose(self) -> None:
        profile = luma_profile.init_profile(
            name="Navigator",
            language="en",
            skill_level="learner",
            domain="software",
            tone="concise",
        )
        # Signal 1: >= 2 handoffs with blockers
        luma_vault.create_handoff(title="Handoff One", project="apoapsis", blockers="Missing fixture")
        luma_vault.create_handoff(title="Handoff Two", project="apoapsis", blockers="Flaky port bind")

        # Signal 2: >= 1 stalled in_progress milestone older than 7 days
        plan = luma_plans.create_plan(title="Apoapsis Plan", project="apoapsis", kind="prd", with_defaults=True)
        old_date = (dt.date.today() - dt.timedelta(days=10)).isoformat() + "T08:00:00"
        conn = luma_memory.get_conn()
        try:
            conn.execute(
                "UPDATE milestones SET status = 'in_progress', created_at = ? WHERE plan_id = ? AND position = 1",
                (old_date, plan["id"]),
            )
            # Signal 3: non-PASS gate receipt
            conn.execute(
                """
                INSERT INTO gate_receipts (
                    project, root_path, policy_version, verdict, score, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                ("apoapsis", self._tmp.name, "1.0", "FAIL", 60, dt.datetime.now().isoformat(timespec="seconds")),
            )
            conn.commit()
        finally:
            conn.close()

        cands = luma_evolve.preview_upgrades(profile, luma_memory.db_path())
        slugs = {c["slug"] for c in cands}
        self.assertIn("blocker-unblock-checklist", slugs)
        self.assertIn("milestone-slicing-guide", slugs)
        self.assertIn("preflight-guard-rule", slugs)
        # Strictly read-only: inbox must still be empty
        self.assertEqual(luma_evolve.list_inbox(), [])

        created = luma_evolve.analyze_and_propose(profile, luma_memory.db_path())
        self.assertGreaterEqual(len(created), 3)
        created_again = luma_evolve.analyze_and_propose(profile, luma_memory.db_path())
        self.assertEqual(created_again, [])

    def test_mcp_pulse_close_stdio(self) -> None:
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
                "params": {
                    "name": "luma_pulse_close",
                    "arguments": {"project": "aphelion", "title": "Aphelion MCP Close", "sync_plans": False},
                },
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
        self.assertEqual(len(lines), 2)
        self.assertTrue(str(lines[0]["result"]["serverInfo"]["version"]).startswith("3."))
        self.assertFalse(lines[1]["result"]["isError"])
        payload = json.loads(lines[1]["result"]["content"][0]["text"])
        self.assertEqual(payload["handoff"]["title"], "Aphelion MCP Close")
        self.assertEqual(payload["handoff"]["project"], "aphelion")

    def test_server_vault_read_auth_and_pulse_close(self) -> None:
        luma_vault.upsert_vault_note(title="Target Hub", body="Central hub note #launch", project="periapsis")
        src = luma_vault.upsert_vault_note(
            title="Source Note",
            body="Links to [[Target Hub]] for review.",
            project="periapsis",
        )

        server, base_url, csrf = luma_server.create_server(port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            # Unauthorized GET /api/vault/read must return 403
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"{base_url}/api/vault/read?ref=target-hub", timeout=5)
            try:
                self.assertEqual(ctx.exception.code, 403)
            finally:
                ctx.exception.close()

            # Authorized GET /api/vault/read returns note + backlinks
            req = urllib.request.Request(
                f"{base_url}/api/vault/read?ref=target-hub",
                headers={"X-Luma-Token": csrf},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data["ok"])
            self.assertEqual(data["note"]["title"], "Target Hub")
            self.assertEqual(len(data["note"]["backlinks"]), 1)
            self.assertEqual(data["note"]["backlinks"][0]["rel_path"], src["rel_path"])

            # Authorized POST /api/pulse/close works cleanly
            post_req = urllib.request.Request(
                f"{base_url}/api/pulse/close",
                data=json.dumps({"project": "periapsis", "title": "HTTP Pulse"}).encode("utf-8"),
                headers={"X-Luma-Token": csrf, "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(post_req, timeout=5) as resp:
                pdata = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(pdata["ok"])
            self.assertEqual(pdata["handoff"]["title"], "HTTP Pulse")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
