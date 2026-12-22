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

import luma_evolve  # noqa: E402
import luma_memory  # noqa: E402
import luma_plans  # noqa: E402
import luma_server  # noqa: E402
import luma_vault  # noqa: E402


class TestLumaVaultAndHandoffs(unittest.TestCase):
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

    def test_handoff_and_bootstrap_resume(self) -> None:
        res = luma_vault.create_handoff(
            title="Syzygy checkpoint",
            project="Syzygy",
            done_summary="Built MCP layer",
            next_steps="Run visual polish",
            blockers="None",
            decisions="Pure stdlib",
            touched_files="luma_mcp.py",
        )
        self.assertIsNotNone(res["vault_note"])
        note_path = luma_vault.vault_dir() / res["vault_note"]["rel_path"]
        self.assertTrue(note_path.is_file())
        self.assertIn("[[Syzygy]]", note_path.read_text(encoding="utf-8"))

        bs = luma_memory.bootstrap_context(project="Syzygy")
        self.assertIsNotNone(bs["latest_handoff"])
        self.assertEqual(bs["latest_handoff"]["title"], "Syzygy checkpoint")
        self.assertEqual(bs["latest_handoff"]["next_steps"], "Run visual polish")

    def test_vault_wikilinks_backlinks_graph_plan_sync_and_snapshot(self) -> None:
        with self.assertRaises(ValueError):
            luma_vault.validate_note_slug("../escape")

        luma_vault.upsert_vault_note(
            title="Umbra Hub",
            body="Main index linking to [[Syzygy Architecture]] #hub",
            tags=["index"],
            project="Umbra",
        )
        luma_vault.upsert_vault_note(
            title="Syzygy Architecture",
            body="See [[Umbra Hub]] and [[Unresolved Idea]] #arch",
            tags=["design"],
            project="Umbra",
        )
        hub = luma_vault.read_vault_note("umbra-hub")
        self.assertEqual(len(hub["backlinks"]), 1)
        self.assertEqual(hub["backlinks"][0]["slug"], "syzygy-architecture")
        self.assertIn("hub", hub["tags"])
        self.assertIn("index", hub["tags"])

        # Sync plan into vault
        luma_plans.create_plan(title="Umbra Roadmap", project="Umbra", kind="prd")
        sync_res = luma_vault.sync_plans_to_vault()
        self.assertEqual(sync_res["synced_count"], 1)

        graph = luma_vault.build_graph()
        node_ids = {n["id"] for n in graph["nodes"]}
        self.assertIn("umbra-hub", node_ids)
        self.assertIn("syzygy-architecture", node_ids)
        self.assertIn("unresolved-idea", node_ids)
        self.assertGreaterEqual(len(graph["edges"]), 2)

        # Snapshot + restore protects vault/
        snap = luma_evolve.create_snapshot("vault-check")
        (luma_vault.vault_dir() / "umbra-hub.md").unlink()
        luma_evolve.rollback_snapshot(snap["id"])
        self.assertTrue((luma_vault.vault_dir() / "umbra-hub.md").is_file())

    def test_mcp_handoff_and_vault_round_trip(self) -> None:
        mcp_script = LIFE_SCRIPTS / "luma_mcp.py"
        messages = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "luma_handoff_manage",
                    "arguments": {"action": "create", "title": "MCP Handoff", "project": "Syzygy", "next_steps": "Ship v3.2"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "luma_vault_manage",
                    "arguments": {"action": "add", "title": "Node A", "body": "Links to [[Node B]] #test"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "resources/read",
                "params": {"uri": "luma://vault/graph"},
            },
        ]
        payload = "\n".join(json.dumps(m) for m in messages) + "\n"
        env = dict(os.environ, LUMA_LIFE_HOME=self._tmp.name)
        proc = subprocess.run([sys.executable, str(mcp_script)], input=payload, capture_output=True, text=True, env=env, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        parsed = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(parsed), 4)
        graph = json.loads(parsed[3]["result"]["contents"][0]["text"])
        self.assertGreaterEqual(len(graph["nodes"]), 2)

    def test_web_app_handoff_and_vault_endpoints(self) -> None:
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

            post("/api/handoffs/create", {"title": "Web Handoff", "project": "Umbra", "done_summary": "UI done"})
            post("/api/vault/add", {"title": "Concept", "body": "Ref [[Umbra]] #idea", "tags": ["note"], "project": "Umbra"})
            req_state = urllib.request.Request(url + "/api/state?project=Umbra", headers={"X-Luma-Token": token})
            with urllib.request.urlopen(req_state, timeout=5) as resp:
                state = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(len(state["handoffs"]), 1)
            self.assertGreaterEqual(len(state["vault_notes"]), 2)
            self.assertGreaterEqual(len(state["vault_graph"]["nodes"]), 2)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
