import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS_DIR = ROOT / "luma-life" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import luma_evolve  # noqa: E402
import luma_life  # noqa: E402
import luma_profile  # noqa: E402
import luma_server  # noqa: E402


class TestLumaServerAndEvolveE2E(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._ai_tmp = tempfile.TemporaryDirectory()
        self._old_home = os.environ.get("LUMA_LIFE_HOME")
        self._old_ai_home = os.environ.get("LUMA_AI_HOME")
        os.environ["LUMA_LIFE_HOME"] = self._tmp.name
        os.environ["LUMA_AI_HOME"] = self._ai_tmp.name
        # Create mocked AI client skill directories
        (Path(self._ai_tmp.name) / ".agents" / "skills").mkdir(parents=True, exist_ok=True)
        (Path(self._ai_tmp.name) / ".claude" / "skills").mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("LUMA_LIFE_HOME", None)
        else:
            os.environ["LUMA_LIFE_HOME"] = self._old_home
        if self._old_ai_home is None:
            os.environ.pop("LUMA_AI_HOME", None)
        else:
            os.environ["LUMA_AI_HOME"] = self._old_ai_home
        self._tmp.cleanup()
        self._ai_tmp.cleanup()

    def test_evolve_analyze_autolink_and_rollback(self) -> None:
        profile = luma_profile.init_profile(
            name="Solstice",
            language="en",
            skill_level="beginner",
            domain="biochemistry",
            tone="plain",
            currency="USD",
        )
        # Seed 2 overdue tasks to trigger focus-triage-rule proposal
        conn = luma_life.get_conn()
        conn.execute("INSERT INTO tasks (title, due_date, priority, created_at) VALUES (?, ?, ?, ?)",
                     ("Overdue assay 1", "2020-01-01", "high", "2020-01-01T00:00:00"))
        conn.execute("INSERT INTO tasks (title, due_date, priority, created_at) VALUES (?, ?, ?, ?)",
                     ("Overdue assay 2", "2020-01-02", "normal", "2020-01-02T00:00:00"))
        conn.commit()
        conn.close()

        created = luma_evolve.analyze_and_propose(profile, luma_life.db_path())
        slugs = {p["slug"] for p in created}
        self.assertIn("domain-biochemistry-lab", slugs)
        self.assertIn("prompt-coach-cheatsheet", slugs)
        self.assertIn("focus-triage-rule", slugs)

        # Second run should be idempotent (no duplicates)
        self.assertEqual(luma_evolve.analyze_and_propose(profile, luma_life.db_path()), [])

        bio_prop = next(p for p in created if p["slug"] == "domain-biochemistry-lab")
        applied = luma_evolve.apply_proposal(bio_prop["id"])
        self.assertTrue(Path(applied["target"]).is_file())
        agents_link = Path(self._ai_tmp.name) / ".agents" / "skills" / "domain-biochemistry-lab"
        claude_link = Path(self._ai_tmp.name) / ".claude" / "skills" / "domain-biochemistry-lab"
        self.assertTrue(agents_link.is_symlink() and (agents_link / "SKILL.md").is_file())
        self.assertTrue(claude_link.is_symlink() and (claude_link / "SKILL.md").is_file())

        # Rollback should remove both custom skill file and orphaned AI client symlinks
        rb = luma_evolve.rollback_snapshot(applied["snapshot"]["id"])
        self.assertFalse(Path(applied["target"]).exists())
        self.assertFalse(agents_link.exists() or agents_link.is_symlink())
        self.assertFalse(claude_link.exists() or claude_link.is_symlink())
        self.assertEqual(len(rb["unlinked_skills"]), 2)

    def test_live_http_server_crud_csrf_and_evolve(self) -> None:
        server, url, token = luma_server.create_server(port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            # 1. GET / returns CSP + subtle signature
            with urllib.request.urlopen(url + "/", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("default-src 'none'", resp.headers.get("Content-Security-Policy", ""))
                html_body = resp.read().decode("utf-8")
                self.assertIn("way_of_avci", html_body)

            def post(path: str, payload: dict, tok: str | None = token) -> tuple[int, dict]:
                headers = {"Content-Type": "application/json"}
                if tok is not None:
                    headers["X-Luma-Token"] = tok
                req = urllib.request.Request(
                    url + path,
                    data=json.dumps(payload).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        return r.status, json.loads(r.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    data = json.loads(exc.read().decode("utf-8"))
                    exc.close()
                    return exc.code, data

            # 2. Missing CSRF token must be blocked with 403
            st, _ = post("/api/tasks/add", {"title": "Blocked"}, tok=None)
            self.assertEqual(st, 403)

            # 3. Full interactive workflow
            st, res = post("/api/profile/update", {
                "name": "Eclipse",
                "language": "en",
                "skill_level": "learner",
                "domain": "game-dev",
                "tone": "concise",
                "currency": "EUR",
            })
            self.assertEqual(st, 200)
            self.assertEqual(res["profile"]["domain"], "game-dev")

            st, t_res = post("/api/tasks/add", {"title": "Test vertical slice", "priority": "high"})
            self.assertEqual(st, 200)
            self.assertEqual(post("/api/tasks/done", {"id": t_res["id"]})[0], 200)
            self.assertEqual(post("/api/notes/add", {"title": "Core loop note", "tag": "design", "body": "Tight jump arc"})[0], 200)
            self.assertEqual(post("/api/expenses/add", {"amount": 19.5, "category": "asset"})[0], 200)

            st, ev_res = post("/api/evolve/analyze", {})
            self.assertEqual(st, 200)
            self.assertGreaterEqual(ev_res["created"], 1)
            prop_id = ev_res["proposals"][0]["id"]
            self.assertEqual(post("/api/evolve/apply", {"id": prop_id})[0], 200)

            req_state = urllib.request.Request(url + "/api/state", headers={"X-Luma-Token": token})
            with urllib.request.urlopen(req_state, timeout=5) as resp:
                state = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(state["profile"]["name"], "Eclipse")
            self.assertEqual(len(state["tasks"]), 1)
            self.assertEqual(state["tasks"][0]["done"], 1)
            self.assertEqual(len(state["notes"]), 1)
            self.assertEqual(len(state["expenses"]), 1)
            self.assertEqual(state["inbox"][0]["status"], "applied")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
