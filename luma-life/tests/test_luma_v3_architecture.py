import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LIFE_SCRIPTS = ROOT / "luma-life" / "scripts"
BUILD_SCRIPTS = ROOT / "luma-build" / "scripts"
for _p in (str(LIFE_SCRIPTS), str(BUILD_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import luma_evolve  # noqa: E402
import luma_gate  # noqa: E402
import luma_life  # noqa: E402
import luma_memory  # noqa: E402
import luma_profile  # noqa: E402
import luma_server  # noqa: E402


class TestLumaV3Architecture(unittest.TestCase):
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

    def test_fts5_turkish_diacritics_symbols_and_archive(self) -> None:
        r1 = luma_memory.store_memory(
            title="Işık ve gölge sistemi",
            content="İstanbul sahnesinde C++ shader a-b testi tamamlandı.",
            kind="decision",
            project="Atlas",
            tags="graphics",
            importance=5,
            source="user",
        )
        self.assertTrue(r1["created"])
        # Exact dedup check
        r_dup = luma_memory.store_memory(
            title="Işık ve gölge sistemi",
            content="İstanbul sahnesinde C++ shader a-b testi tamamlandı.",
            kind="decision",
            project="Atlas",
            tags="graphics",
        )
        self.assertFalse(r_dup["created"])
        self.assertTrue(r_dup["deduplicated"])

        for q in ("IŞIK", "ışık", "isik", "İstanbul", "istanbul", "C++", "a-b", 'OR "test"', ""):
            res = luma_memory.search_memories(q, project="Atlas")
            if q in ('OR "test"',):
                # Must never throw syntax error
                self.assertIn("results", res)
            else:
                self.assertGreaterEqual(len(res["results"]), 1, f"Query failed to match: {q!r}")

        # Project isolation
        self.assertEqual(luma_memory.search_memories("isik", project="Other")["results"], [])

        # Archive hides from active search; unarchive restores
        mid = r1["memory"]["id"]
        luma_memory.archive_memory(mid, archived=True)
        self.assertEqual(luma_memory.search_memories("isik", project="Atlas")["results"], [])
        luma_memory.archive_memory(mid, archived=False)
        self.assertEqual(len(luma_memory.search_memories("isik", project="Atlas")["results"]), 1)

        # Incremental bootstrap
        b1 = luma_memory.bootstrap_context(project="Atlas")
        self.assertFalse(b1["unchanged"])
        self.assertEqual(len(b1["recent_memories"]), 1)
        b2 = luma_memory.bootstrap_context(project="Atlas", since_revision=b1["revision"])
        self.assertTrue(b2["unchanged"])

    def test_mcp_stdio_transcript_and_protocol_purity(self) -> None:
        mcp_script = LIFE_SCRIPTS / "luma_mcp.py"
        messages = [
            "{not-valid-json",
            {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "method": "notifications/unknown_event"},
            {"jsonrpc": "2.0", "id": 1, "method": "ping"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "luma_memory_store",
                    "arguments": {
                        "title": "MCP Anti-Loop",
                        "content": "Avoid /var vs /private/var mismatch on macOS.",
                        "kind": "anti_loop",
                        "project": "Core",
                        "importance": 5,
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "luma_memory_search", "arguments": {"query": "macOS", "project": "Core"}},
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "luma_bootstrap", "arguments": {"project": "Core"}},
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "luma_unknown_tool", "arguments": {}},
            },
        ]
        stdin_payload = "\n".join(m if isinstance(m, str) else json.dumps(m) for m in messages) + "\n"
        env = dict(os.environ, LUMA_LIFE_HOME=self._tmp.name)
        proc = subprocess.run(
            [sys.executable, str(mcp_script)],
            input=stdin_payload,
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        # 10 inputs minus 2 silent notifications = EXACTLY 8 JSON responses
        self.assertEqual(len(lines), 8, f"Unexpected stdout lines: {lines}")
        parsed = [json.loads(ln) for ln in lines]

        # Parse error (-32700)
        self.assertEqual(parsed[0]["error"]["code"], -32700)
        # id=0 preserved!
        self.assertEqual(parsed[1]["id"], 0)
        self.assertIs(type(parsed[1]["id"]), int)
        self.assertEqual(parsed[1]["result"]["protocolVersion"], "2024-11-05")
        # ping
        self.assertEqual(parsed[2]["id"], 1)
        # tools/list exposes all 10 tools
        tool_names = {t["name"] for t in parsed[3]["result"]["tools"]}
        self.assertIn("luma_bootstrap", tool_names)
        self.assertIn("luma_gate_scan", tool_names)
        # memory search found stored record
        search_payload = json.loads(parsed[5]["result"]["content"][0]["text"])
        self.assertEqual(len(search_payload["results"]), 1)
        # bootstrap includes anti_loop fix
        bs_payload = json.loads(parsed[6]["result"]["content"][0]["text"])
        self.assertEqual(len(bs_payload["anti_loop_fixes"]), 1)
        # unknown tool returns isError=True (not JSON-RPC transport error)
        self.assertTrue(parsed[7]["result"]["isError"])

    def test_atomic_restore_rejects_empty_wal_and_corrupt_db(self) -> None:
        luma_profile.init_profile(name="SafeOwner", language="en", domain="software")
        luma_memory.store_memory(title="Keep", content="Critical record", kind="fact")
        base = Path(self._tmp.name)

        # 1. Empty zip must fail and leave profile intact
        empty_zip = base / "empty.zip"
        with zipfile.ZipFile(empty_zip, "w"):
            pass
        with self.assertRaises(ValueError):
            luma_evolve.restore_archive(empty_zip)
        self.assertEqual(luma_profile.load_profile()["name"], "SafeOwner")

        # 2. luma.db-wal and profile.json.bak must be rejected (exact allowlist!)
        sneaky_zip = base / "sneaky.zip"
        with zipfile.ZipFile(sneaky_zip, "w") as z:
            z.writestr("luma.db-wal", b"evil")
        with self.assertRaises(ValueError):
            luma_evolve.restore_archive(sneaky_zip)

        bak_zip = base / "bak.zip"
        with zipfile.ZipFile(bak_zip, "w") as z:
            z.writestr("profile.json.bak", b"{}")
        with self.assertRaises(ValueError):
            luma_evolve.restore_archive(bak_zip)

        # 3. Corrupt SQLite inside ZIP must fail without clobbering live DB
        corrupt_zip = base / "corrupt.zip"
        with zipfile.ZipFile(corrupt_zip, "w") as z:
            z.writestr("luma.db", b"not a sqlite database")
        with self.assertRaises(ValueError):
            luma_evolve.restore_archive(corrupt_zip)
        self.assertEqual(len(luma_memory.search_memories("Critical")["results"]), 1)

    def test_web_auth_host_origin_and_project_scope_over_30_notes(self) -> None:
        # Seed 35 notes in "Other" and 1 note in "Atlas"
        conn = luma_memory.get_conn()
        conn.execute("INSERT INTO notes (title, body, tag, created_at, project) VALUES (?, ?, ?, ?, ?)",
                     ("Atlas Note", "Should be visible", "core", "2026-12-22T00:00:00", "Atlas"))
        for i in range(35):
            conn.execute("INSERT INTO notes (title, body, tag, created_at, project) VALUES (?, ?, ?, ?, ?)",
                         (f"Other {i}", "Noise", "misc", "2026-12-22T00:00:01", "Other"))
        conn.commit()
        conn.close()

        server, url, token = luma_server.create_server(port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            # Unauthorized GET /api/state MUST return 403
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(url + "/api/state", timeout=5)
            self.assertEqual(ctx.exception.code, 403)
            ctx.exception.close()

            # DNS rebinding Host header MUST return 403
            bad_host_req = urllib.request.Request(
                url + "/api/state",
                headers={"Host": "evil.example.com", "X-Luma-Token": token},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                urllib.request.urlopen(bad_host_req, timeout=5)
            self.assertEqual(ctx2.exception.code, 403)
            ctx2.exception.close()

            # Scoped GET /api/state?project=Atlas finds the 1 Atlas note despite 35 newer Other notes
            ok_req = urllib.request.Request(url + "/api/state?project=Atlas", headers={"X-Luma-Token": token})
            with urllib.request.urlopen(ok_req, timeout=5) as resp:
                state = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(len(state["notes"]), 1)
            self.assertEqual(state["notes"][0]["title"], "Atlas Note")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_luma_gate_static_redaction_symlink_and_content_fingerprint(self) -> None:
        with tempfile.TemporaryDirectory() as proj_dir, tempfile.TemporaryDirectory() as outside_dir:
            proj = Path(proj_dir)
            outside = Path(outside_dir)
            secret_file = outside / "outside.py"
            secret_file.write_text("x = 1\n", encoding="utf-8")

            fake_aws = "".join(["AK", "IA", "01234567", "89ABCDEF"])
            (proj / "app.py").write_text(f"KEY = '{fake_aws}'\n", encoding="utf-8")
            (proj / "requirements.txt").write_text("pytest\n", encoding="utf-8")
            try:
                (proj / "escape.py").symlink_to(secret_file)
            except OSError as exc:
                if getattr(exc, "winerror", None) == 1314:
                    self.skipTest("Windows symlink privilege unavailable")
                raise

            scan = luma_gate.scan_repo(proj)
            self.assertFalse(scan["passed"])
            serialized = json.dumps(scan)
            # Raw secret MUST NEVER appear in output (redacted!)
            self.assertNotIn(fake_aws, serialized)
            self.assertIn("aws-access-key", serialized)
            self.assertIn("symlink-escape", serialized)
            self.assertIn("python", scan["stack"])

            # Verify content-tree fingerprint changes when staged content changes under same HEAD
            subprocess.run(["git", "init"], cwd=str(proj), check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "luma-test"], cwd=str(proj), check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=str(proj), check=True)
            (proj / "app.py").write_text("def ok():\n    return 42\n", encoding="utf-8")
            (proj / "escape.py").unlink()
            subprocess.run(["git", "add", "."], cwd=str(proj), check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=str(proj), check=True, capture_output=True)

            r1 = luma_gate.verify_repo(proj, test_cmd=[sys.executable, "-c", "assert 1 == 1"])
            self.assertEqual(r1["verdict"], "PASS")
            # Stage change WITHOUT changing HEAD
            (proj / "app.py").write_text("def ok():\n    return 99\n", encoding="utf-8")
            subprocess.run(["git", "add", "app.py"], cwd=str(proj), check=True)
            r2 = luma_gate.verify_repo(proj, test_cmd=[sys.executable, "-c", "assert 1 == 1"])
            self.assertEqual(r1["fingerprint"]["head_sha"], r2["fingerprint"]["head_sha"])
            self.assertNotEqual(r1["fingerprint"]["index_tree_sha"], r2["fingerprint"]["index_tree_sha"])
            # Latest receipt persisted in luma.db
            self.assertIsNotNone(luma_memory.latest_gate_receipt(proj.name))

    def test_eco_budget_mode_trims_bootstrap(self) -> None:
        conn = luma_memory.get_conn()
        for i in range(8):
            conn.execute(
                "INSERT INTO tasks (title, due_date, priority, created_at, project) VALUES (?, '', 'normal', '2026-12-22T00:00:00', 'Eco')",
                (f"Task {i}",),
            )
        conn.commit()
        conn.close()
        for i in range(6):
            luma_memory.store_memory(title=f"Mem {i}", content=f"Content {i}", kind="fact", project="Eco")

        eco_prof = luma_profile.init_profile(name="Saver", language="en", budget_mode="eco")
        bs = luma_memory.bootstrap_context(project="Eco", profile=eco_prof)
        self.assertEqual(bs["budget_mode"], "eco")
        self.assertLessEqual(len(bs["open_tasks"]), 5)
        self.assertLessEqual(len(bs["recent_memories"]), 4)


if __name__ == "__main__":
    unittest.main()
