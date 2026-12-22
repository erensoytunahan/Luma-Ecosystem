import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LIFE_SCRIPTS = ROOT / "luma-life" / "scripts"
if str(LIFE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(LIFE_SCRIPTS))

import luma_life  # noqa: E402
import luma_memory  # noqa: E402
import luma_plans  # noqa: E402
import luma_profile  # noqa: E402
import luma_server  # noqa: E402


class TestLumaAdaptivePlans(unittest.TestCase):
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

    def test_profile_adaptation_custom_kind_sections_and_task_promotion(self) -> None:
        self.assertEqual(luma_plans.recommended_kind({"domain": "game-dev", "skill_level": "pro"}), "gdd")
        self.assertEqual(luma_plans.recommended_kind({"domain": "biochemistry", "skill_level": "pro"}), "research_plan")
        self.assertEqual(luma_plans.recommended_kind({"domain": "journalism", "skill_level": "learner"}), "story_brief")
        self.assertEqual(luma_plans.recommended_kind({"domain": "software", "skill_level": "pro"}), "prd")
        self.assertEqual(luma_plans.recommended_kind({"domain": "student", "skill_level": "learner"}), "roadmap")
        self.assertEqual(luma_plans.recommended_kind({"domain": "general", "skill_level": "beginner"}), "goal_plan")

        prof = luma_profile.init_profile(name="Perihelion", language="en", domain="game-dev", skill_level="pro")
        plan = luma_plans.create_plan(title="Starlight Platformer", project="Starlight", profile=prof)
        self.assertEqual(plan["kind"], "gdd")
        self.assertEqual(len(plan["milestones"]), 3)

        # Custom section
        updated = luma_plans.set_custom_section(plan["id"], "Audio Direction", "Warm retro synth")
        self.assertEqual(updated["custom_sections"]["Audio Direction"], "Warm retro synth")

        # Custom milestone + status + promote to task
        m4 = luma_plans.add_milestone(plan["id"], "Demo build", deliverable="Itch.io ZIP", due_date="2026-12-30")
        self.assertEqual(m4["code"], "M4")
        ms_done = luma_plans.set_milestone_status(m4["id"], "done")
        self.assertEqual(ms_done["status"], "done")
        promoted = luma_plans.milestone_to_task(m4["id"])
        self.assertTrue(promoted["ok"])
        self.assertEqual(promoted["project"], "Starlight")

        # Custom arbitrary kind
        custom = luma_plans.create_plan(title="Q1 Editorial", project="Aphelion", kind="content-calendar", profile=prof)
        self.assertEqual(custom["kind"], "content-calendar")

        # Markdown export includes custom section and milestone checklist
        md = luma_plans.render_plan_markdown(plan["id"])
        self.assertIn("Audio Direction", md)
        self.assertIn("Warm retro synth", md)
        self.assertIn("[x] **M4** Demo build", md)

        # Bootstrap surfaces active plans and respects eco cap
        bs = luma_memory.bootstrap_context(project="Starlight", profile={**prof, "budget_mode": "eco"})
        self.assertEqual(len(bs["active_plans"]), 1)
        self.assertEqual(bs["active_plans"][0]["milestone_progress"], "1/4")

    def test_mcp_plan_manage_round_trip(self) -> None:
        mcp_script = LIFE_SCRIPTS / "luma_mcp.py"
        messages = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "luma_plan_manage",
                    "arguments": {"action": "create", "title": "Assay Study", "project": "BioLab", "kind": "research_plan"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "luma_plan_manage",
                    "arguments": {"action": "add_section", "id": 1, "heading": "Controls", "content": "Negative + blank"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "luma_plan_manage", "arguments": {"action": "export_md", "id": 1}},
            },
        ]
        payload = "\n".join(json.dumps(m) for m in messages) + "\n"
        env = dict(os.environ, LUMA_LIFE_HOME=self._tmp.name)
        proc = subprocess.run([sys.executable, str(mcp_script)], input=payload, capture_output=True, text=True, env=env, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        parsed = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(parsed), 4)
        md = json.loads(parsed[3]["result"]["content"][0]["text"])["markdown"]
        self.assertIn("Controls", md)
        self.assertIn("Negative + blank", md)

    def test_web_app_plan_endpoints(self) -> None:
        server, url, token = luma_server.create_server(port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            def post(path: str, body: dict) -> dict:
                req = urllib.request.Request(
                    url + path,
                    data=json.dumps(body).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-Luma-Token": token},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return json.loads(resp.read().decode("utf-8"))

            created = post("/api/plans/create", {"title": "Web PRD", "project": "SampleProject", "kind": "prd"})
            plan_id = created["plan"]["id"]
            ms = post("/api/plans/milestone/add", {"plan_id": plan_id, "title": "Launch check"})
            post("/api/plans/milestone/status", {"milestone_id": ms["milestone"]["id"], "status": "done"})
            post("/api/plans/milestone/to-task", {"milestone_id": ms["milestone"]["id"]})

            req_state = urllib.request.Request(url + "/api/state?project=SampleProject", headers={"X-Luma-Token": token})
            with urllib.request.urlopen(req_state, timeout=5) as resp:
                state = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(len(state["plans"]), 1)
            self.assertEqual(state["plans"][0]["progress"]["done"], 1)
            self.assertEqual(len(state["tasks"]), 1)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
