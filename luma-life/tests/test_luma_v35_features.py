"""Tests for Luma Ecosystem v3.5.0 features: friction loop, weekly auto-R&D, packs, MCP PII redaction, UI v3.5."""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest
import urllib.request
import zipfile
from pathlib import Path
from threading import Thread

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import luma_evolve  # noqa: E402
import luma_friction  # noqa: E402
import luma_mcp  # noqa: E402
import luma_memory  # noqa: E402
import luma_pack  # noqa: E402
import luma_profile  # noqa: E402
import luma_server  # noqa: E402
import luma_ui  # noqa: E402
import luma_vault  # noqa: E402


class LumaV35FeaturesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.home = self.root / "luma-home"
        self.old_env = os.environ.get("LUMA_LIFE_HOME")
        os.environ["LUMA_LIFE_HOME"] = str(self.home)
        luma_profile.init_profile(
            name="Demo User",
            language="en",
            skill_level="pro",
            domain="software",
            tone="concise",
            budget_mode="eco",
            currency="USD",
        )

    def tearDown(self) -> None:
        if self.old_env is None:
            os.environ.pop("LUMA_LIFE_HOME", None)
        else:
            os.environ["LUMA_LIFE_HOME"] = self.old_env
        self._tmp.cleanup()

    def test_schema_v5_and_friction_loop(self) -> None:
        conn = luma_memory.get_conn()
        try:
            ver = int(conn.execute("PRAGMA user_version").fetchone()[0])
            self.assertGreaterEqual(ver, 5)
        finally:
            conn.close()

        r1 = luma_friction.log_friction(
            project="alpha",
            fingerprint="Slow-Tests",
            session_id="s1",
            summary="Tests take too long",
            minutes_lost=8,
            occurred_at="2026-12-01T10:00:00",
        )
        dup = luma_friction.log_friction(
            project="alpha",
            fingerprint="slow-tests",
            session_id="s1",
            summary="Duplicate in same session",
            minutes_lost=8,
            occurred_at="2026-12-01T10:05:00",
        )
        self.assertTrue(r1["inserted"])
        self.assertFalse(dup["inserted"])
        self.assertEqual(len(luma_friction.list_candidates(min_sessions=2)), 0)

        luma_friction.log_friction(
            project="alpha",
            fingerprint="slow-tests",
            session_id="s2",
            summary="Still slow",
            minutes_lost=12,
            occurred_at="2026-12-02T10:00:00",
        )
        cands = luma_friction.list_candidates(min_sessions=2)
        self.assertEqual(len(cands), 1)
        self.assertEqual(cands[0]["session_count"], 2)

        luma_friction.resolve_friction(
            project="alpha",
            fingerprint="slow-tests",
            decision="Parallelized runner",
            applied_at="2026-12-03T10:00:00",
        )
        self.assertEqual(len(luma_friction.list_candidates(min_sessions=2)), 0)

        # Duplicate replay must NOT reopen
        replay = luma_friction.log_friction(
            project="alpha",
            fingerprint="slow-tests",
            session_id="s2",
            occurred_at="2026-12-05T10:00:00",
        )
        self.assertFalse(replay["inserted"])
        self.assertFalse(replay["reopened"])

        # New session after applied_at DOES reopen
        re = luma_friction.log_friction(
            project="alpha",
            fingerprint="slow-tests",
            session_id="s3",
            occurred_at="2026-12-05T10:00:00",
        )
        self.assertTrue(re["reopened"])
        self.assertEqual(luma_friction.list_candidates(min_sessions=2)[0]["status"], "reopened")

    def test_weekly_rd_and_safe_auto_upgrade(self) -> None:
        luma_friction.log_friction(project="app", fingerprint="flaky-build", session_id="w1", minutes_lost=10)
        luma_friction.log_friction(project="app", fingerprint="flaky-build", session_id="w2", minutes_lost=15)

        res = luma_friction.weekly_rd(project="app", auto_apply_safe=True)
        self.assertTrue(res["ok"])
        self.assertTrue(res["vault_rel_path"].startswith("weekly/"))
        weekly_file = luma_vault.vault_dir() / res["vault_rel_path"]
        self.assertTrue(weekly_file.is_file())
        self.assertIn("flaky-build", weekly_file.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(res["auto_applied"]), 1)

    def test_pack_export_import_and_security_walls(self) -> None:
        # Clean custom rule exports and imports cleanly
        rules_dir = self.home / "custom-rules"
        rules_dir.mkdir(parents=True, exist_ok=True)
        (rules_dir / "clean-guide.md").write_text("# Clean Guide\nAlways verify before shipping.\n", encoding="utf-8")

        exp = luma_pack.export_pack("demo-pack", description="Starter clean pack")
        self.assertTrue(exp["ok"], exp)
        self.assertGreaterEqual(exp["gate_score"], 90)
        zp = exp["output_path"]

        dry = luma_pack.import_pack(zp, apply=False)
        self.assertTrue(dry["ok"])
        self.assertEqual(dry["mode"], "dry-run")

        # Remove original and apply import
        (rules_dir / "clean-guide.md").unlink()
        imp = luma_pack.import_pack(zp, apply=True)
        self.assertTrue(imp["ok"], imp)
        self.assertTrue((rules_dir / "clean-guide.md").is_file())

        # PII in pack must block export
        synth_email = "user" + "@" + "example.invalid"
        (rules_dir / "bad-pii.md").write_text(f"Contact {synth_email}\n", encoding="utf-8")
        blocked_exp = luma_pack.export_pack("bad-pack")
        self.assertFalse(blocked_exp["ok"])
        self.assertEqual(blocked_exp["code"], "PACK_GATE_BLOCKED")
        (rules_dir / "bad-pii.md").unlink()

        # PII in pack description must also block export
        bad_desc = luma_pack.export_pack("desc-pii", description=f"Owner {synth_email}")
        self.assertFalse(bad_desc["ok"])
        self.assertEqual(bad_desc["code"], "PACK_GATE_BLOCKED")

        # Missing manifest must block import
        no_man_zip = self.root / "noman.zip"
        with zipfile.ZipFile(no_man_zip, "w") as zf:
            zf.writestr("custom-rules/only.md", "# Only\nNo manifest.\n")
        nm_res = luma_pack.import_pack(str(no_man_zip), apply=True)
        self.assertFalse(nm_res["ok"])
        self.assertEqual(nm_res["code"], "MISSING_MANIFEST")

        # Zip-Slip archive must be blocked on import
        slip_zip = self.root / "slip.zip"
        with zipfile.ZipFile(slip_zip, "w") as zf:
            zf.writestr("../escape.md", "evil")
        slip_res = luma_pack.import_pack(str(slip_zip), apply=True)
        self.assertFalse(slip_res["ok"])
        self.assertEqual(slip_res["code"], "ZIP_SLIP_BLOCKED")

        # Symlink archive must be blocked on import
        sym_zip = self.root / "sym.zip"
        with zipfile.ZipFile(sym_zip, "w") as zf:
            zi = zipfile.ZipInfo("custom-rules/link.md")
            zi.create_system = 3
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(zi, "/etc/passwd")
        sym_res = luma_pack.import_pack(str(sym_zip), apply=True)
        self.assertFalse(sym_res["ok"])
        self.assertEqual(sym_res["code"], "SYMLINK_BLOCKED")

    def test_project_isolation_and_vault_symlink_guard(self) -> None:
        luma_vault.pulse_close(project="proj-a", title="A Handoff", next_steps="Secret step A", sync_plans=False)
        pb = luma_vault.pulse_open(project="proj-b", profile=luma_profile.load_profile())
        self.assertIsNone(pb["latest_handoff"])
        self.assertNotIn("Secret step A", pb["eco_prompt"])

        # Symlink vault dir must be rejected
        outside = self.root / "outside_vault"
        outside.mkdir()
        alt_home = self.root / "sym_home"
        alt_home.mkdir()
        try:
            (alt_home / "vault").symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege unavailable")
            raise
        os.environ["LUMA_LIFE_HOME"] = str(alt_home)
        with self.assertRaises(PermissionError):
            luma_vault.vault_dir()

    def test_mcp_v35_tools_and_pii_redaction(self) -> None:
        r_list = luma_mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {t["name"] for t in r_list["result"]["tools"]}
        self.assertGreaterEqual(len(names), 18)
        for expected in ("luma_pulse_weekly", "luma_friction_log", "luma_friction_candidates"):
            self.assertIn(expected, names)

        synth_email = "private" + "@" + "example.invalid"
        luma_mcp.handle_request({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "luma_friction_log",
                "arguments": {"project": "m", "fingerprint": "fp-pii", "session_id": "s1", "summary": f"mail {synth_email}"},
            },
        })
        luma_mcp.handle_request({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "luma_friction_log",
                "arguments": {"project": "m", "fingerprint": "fp-pii", "session_id": "s2", "summary": f"mail {synth_email}"},
            },
        })
        r_c = luma_mcp.handle_request({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "luma_friction_candidates", "arguments": {"project": "m"}},
        })
        txt = r_c["result"]["content"][0]["text"]
        self.assertNotIn(synth_email, txt)
        self.assertIn("[REDACTED_EMAIL]", txt)

        # String "false" must NOT trigger auto_apply_safe
        wk_str = luma_mcp.handle_request({
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "luma_pulse_weekly", "arguments": {"project": "m", "auto_apply_safe": "false"}},
        })
        wk_data = json.loads(wk_str["result"]["content"][0]["text"])
        self.assertEqual(wk_data["auto_applied"], [])

        # MCP resources/read must also redact PII
        luma_profile.init_profile(name=synth_email, language="en", skill_level="pro", domain="software", tone="concise", budget_mode="eco", currency="USD")
        r_prof = luma_mcp.handle_request({"jsonrpc": "2.0", "id": 6, "method": "resources/read", "params": {"uri": "luma://profile"}})
        self.assertNotIn(synth_email, r_prof["result"]["contents"][0]["text"])

    def test_ui_v35_and_api_routes(self) -> None:
        html = luma_ui.render_app_html("tok-test")
        self.assertIn("cmd-palette", html)
        self.assertIn("weekly-rd-card", html)
        self.assertIn("role=\"tablist\"", html)
        self.assertNotIn(".innerHTML", html)
        self.assertIn("way_of_avci", html)

        server, url, token = luma_server.create_server(port=0)
        th = Thread(target=server.serve_forever, daemon=True)
        th.start()
        try:
            def _post(path: str, payload: dict) -> dict:
                req = urllib.request.Request(
                    f"{url}{path}",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-Luma-Token": token},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return json.loads(resp.read().decode("utf-8"))

            def _get(path: str) -> dict:
                req = urllib.request.Request(f"{url}{path}", headers={"X-Luma-Token": token})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return json.loads(resp.read().decode("utf-8"))

            _post("/api/friction/log", {"project": "web", "fingerprint": "ui-bug", "session_id": "a1"})
            _post("/api/friction/log", {"project": "web", "fingerprint": "ui-bug", "session_id": "a2"})
            cands = _get("/api/friction/candidates?project=web")
            self.assertEqual(len(cands["candidates"]), 1)

            wk = _post("/api/pulse/weekly", {"project": "web", "auto_apply_safe": False})
            self.assertTrue(wk["ok"])
            self.assertTrue(wk["vault_rel_path"].startswith("weekly/"))
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
