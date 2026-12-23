#!/usr/bin/env python3
"""Unit tests for Luma Voice DNA and editorial voice-drift checks."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import luma_editorial  # noqa: E402
import luma_life  # noqa: E402
import luma_mcp  # noqa: E402
import luma_voice  # noqa: E402


SHORT_VARIED_SAMPLE = (
    "We ran the test twice. "
    "Both runs finished quickly and stayed well within memory limits across every input fixture. "
    "No temp files stayed behind. "
    "However, latency shifted slightly when we added a larger index file on the second pass. "
    "Overall it looks solid. "
    "Because the parser skips empty lines early, the output stays easy to read and audit."
)

LONG_UNIFORM_EM_DASH_BULLETS = (
    "- This very long sentence — with an extra aside — keeps rolling along at roughly the same steady length every time.\n"
    "- Another equally long sentence — also carrying an aside — follows the exact same mechanical cadence throughout the entire draft.\n"
    "- A third matching sentence — packed with extra words — mirrors the rhythm and pushes the average length even higher today.\n"
    "- One more uniform bullet — complete with another pause — repeats the same template structure without any short punchy lines.\n"
)


class TestLumaVoiceDNA(unittest.TestCase):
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

    def test_learn_from_files_stores_metrics_only_and_blocks_symlinks(self) -> None:
        root = Path(self._tmp.name)
        sample_file = root / "sample.md"
        secret_phrase = "UNIQUE_RAW_SAMPLE_SENTINEL_12345"
        sample_file.write_text(f"{SHORT_VARIED_SAMPLE} {secret_phrase}.", encoding="utf-8")

        res = luma_voice.learn_from_files([sample_file], style="academic", lang="en")
        self.assertTrue(res["ok"])
        self.assertEqual(res["profile"]["style"], "academic")

        raw_store = (root / "voice_dna.json").read_text(encoding="utf-8")
        self.assertNotIn(secret_phrase, raw_store)
        self.assertNotIn("We ran the test twice", raw_store)

        link = root / "link.md"
        os.symlink(sample_file, link)
        with self.assertRaises(ValueError):
            luma_voice.learn_from_files([link], style="academic")

    def test_multi_style_isolation_and_reset(self) -> None:
        luma_voice.learn_from_texts([SHORT_VARIED_SAMPLE], style="academic", lang="en")
        luma_voice.learn_from_texts([LONG_UNIFORM_EM_DASH_BULLETS], style="work", lang="en")
        self.assertEqual(luma_voice.list_styles(), ["academic", "work"])

        luma_voice.reset_style("work")
        self.assertEqual(luma_voice.list_styles(), ["academic"])

        luma_voice.reset_style(all_styles=True)
        self.assertEqual(luma_voice.list_styles(), [])

    def test_add_rule_validation(self) -> None:
        res = luma_voice.add_rule("Avoid em-dashes and keep paragraphs concise.", style="academic")
        self.assertTrue(res["ok"])
        self.assertEqual(len(res["rules"]), 1)

        fake_email = "test" + "@" + "example.invalid"
        for bad in ("", "line1\nline2", "bad\x00rule", f"email {fake_email}", "x" * 300):
            with self.assertRaises(ValueError):
                luma_voice.add_rule(bad, style="academic")

    def test_voice_card_and_editorial_drift_detection(self) -> None:
        missing = luma_voice.build_voice_card("unknown_style")
        self.assertFalse(missing["found"])

        luma_voice.learn_from_texts([SHORT_VARIED_SAMPLE], style="academic", lang="en")
        luma_voice.add_rule("Prefer short openings.", style="academic")
        card = luma_voice.build_voice_card("academic")
        self.assertTrue(card["found"])
        self.assertIn("Prefer short openings.", card["card_text"])

        # Matching prose produces no VOICE_DRIFT findings
        clean_res = luma_editorial.analyze_text(SHORT_VARIED_SAMPLE, mode="general", lang="en", voice_style="academic")
        clean_codes = [f["code"] for f in clean_res["findings"]]
        self.assertFalse(any(c.startswith("VOICE_DRIFT_") for c in clean_codes))

        # Divergent prose triggers cadence, punctuation, and structure drift
        drift_res = luma_editorial.analyze_text(LONG_UNIFORM_EM_DASH_BULLETS, mode="general", lang="en", voice_style="academic")
        drift_codes = {f["code"] for f in drift_res["findings"]}
        self.assertIn("VOICE_DRIFT_CADENCE", drift_codes)
        self.assertIn("VOICE_DRIFT_PUNCTUATION", drift_codes)
        self.assertIn("VOICE_DRIFT_STRUCTURE", drift_codes)

    def test_cli_and_mcp_voice_hooks(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = luma_life.main(["voice", "learn", "--text", SHORT_VARIED_SAMPLE, "--style", "default", "--lang", "en", "--json"])
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads(buf.getvalue())["ok"])

        buf_c = io.StringIO()
        with redirect_stdout(buf_c):
            rc_c = luma_life.main(["voice", "card", "--style", "default", "--json"])
        self.assertEqual(rc_c, 0)
        self.assertTrue(json.loads(buf_c.getvalue())["found"])

        buf_e = io.StringIO()
        with redirect_stdout(buf_e):
            rc_e = luma_life.main(["editorial", "check", "--text", LONG_UNIFORM_EM_DASH_BULLETS, "--voice", "default", "--json"])
        self.assertEqual(rc_e, 0)
        ed_payload = json.loads(buf_e.getvalue())
        self.assertEqual(ed_payload["voice_style"], "default")
        self.assertTrue(any(f["code"].startswith("VOICE_DRIFT_") for f in ed_payload["findings"]))

        listed = luma_mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        tool_names = [t["name"] for t in listed["result"]["tools"]]
        self.assertIn("luma_voice_card", tool_names)

        vc_resp = luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "luma_voice_card", "arguments": {"style": "default"}},
            }
        )
        self.assertFalse(vc_resp["result"]["isError"])
        self.assertTrue(json.loads(vc_resp["result"]["content"][0]["text"])["found"])

        ed_resp = luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "luma_editorial_check",
                    "arguments": {
                        "text": LONG_UNIFORM_EM_DASH_BULLETS,
                        "mode": "general",
                        "lang": "en",
                        "voice_style": "default",
                    },
                },
            }
        )
        self.assertFalse(ed_resp["result"]["isError"])
        mcp_ed = json.loads(ed_resp["result"]["content"][0]["text"])
        self.assertTrue(any(f["code"].startswith("VOICE_DRIFT_") for f in mcp_ed["findings"]))

    def test_unicode_pii_and_corrupt_store_refusal(self) -> None:
        sample_id = "örnek-test-000"
        uni_email = f"{sample_id}@example.invalid"
        with self.assertRaises(ValueError):
            luma_voice.add_rule(f"Mail {uni_email}", style="academic")

        ed = luma_editorial.analyze_text(f"Oran %35 arttı {uni_email}", mode="academic", lang="tr")
        self.assertNotIn(uni_email, json.dumps(ed, ensure_ascii=False))
        self.assertIn("[REDACTED_EMAIL]", json.dumps(ed, ensure_ascii=False))

        mcp_res = luma_mcp._redact_pii({"note": f"Reach {uni_email} in /Users/{sample_id}/docs"})
        self.assertNotIn(uni_email, json.dumps(mcp_res, ensure_ascii=False))
        self.assertNotIn(sample_id, json.dumps(mcp_res, ensure_ascii=False))

        # Corrupt voice_dna.json must refuse writes instead of silently wiping data
        store_path = Path(self._tmp.name) / "voice_dna.json"
        corrupt_bytes = "{broken json"
        store_path.write_text(corrupt_bytes, encoding="utf-8")
        with self.assertRaises(ValueError):
            luma_voice.learn_from_texts([SHORT_VARIED_SAMPLE], style="academic", lang="en")
        self.assertEqual(store_path.read_text(encoding="utf-8"), corrupt_bytes)

    def test_mcp_voice_manage_friction_resolve_bootstrap_and_dot_mcp_json(self) -> None:
        root_mcp = Path(__file__).resolve().parent.parent.parent / ".mcp.json"
        self.assertTrue(root_mcp.is_file())
        raw_mcp = root_mcp.read_text(encoding="utf-8")
        self.assertNotIn("/Users/", raw_mcp)
        self.assertNotIn("/home/", raw_mcp)
        cfg = json.loads(raw_mcp)
        self.assertEqual(cfg["mcpServers"]["luma"]["args"], ["luma-life/scripts/luma_mcp.py"])

        # MCP luma_voice_manage: learn -> rule_add -> list -> card -> PII reject
        r_learn = luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {
                    "name": "luma_voice_manage",
                    "arguments": {"action": "learn", "style": "work", "text": SHORT_VARIED_SAMPLE, "lang": "en"},
                },
            }
        )
        self.assertFalse(r_learn["result"]["isError"])

        r_rule = luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {
                    "name": "luma_voice_manage",
                    "arguments": {"action": "rule_add", "style": "work", "rule": "Lead with the outcome."},
                },
            }
        )
        self.assertFalse(r_rule["result"]["isError"])

        fake_email = "bad" + "@" + "example.invalid"
        r_pii = luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 12,
                "method": "tools/call",
                "params": {
                    "name": "luma_voice_manage",
                    "arguments": {"action": "rule_add", "style": "work", "rule": f"Ping {fake_email}"},
                },
            }
        )
        self.assertTrue(r_pii["result"]["isError"])

        r_list = luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 13,
                "method": "tools/call",
                "params": {"name": "luma_voice_manage", "arguments": {"action": "list"}},
            }
        )
        self.assertIn("work", json.loads(r_list["result"]["content"][0]["text"])["styles"])

        r_boot = luma_mcp.handle_request(
            {"jsonrpc": "2.0", "id": 14, "method": "tools/call", "params": {"name": "luma_bootstrap", "arguments": {}}}
        )
        boot_payload = json.loads(r_boot["result"]["content"][0]["text"])
        self.assertIn("work", boot_payload["voice_styles"])

        # MCP luma_friction_log -> luma_friction_resolve
        luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 15,
                "method": "tools/call",
                "params": {
                    "name": "luma_friction_log",
                    "arguments": {"project": "demo", "fingerprint": "retry-loop", "session_id": "s1"},
                },
            }
        )
        r_res = luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 16,
                "method": "tools/call",
                "params": {
                    "name": "luma_friction_resolve",
                    "arguments": {"project": "demo", "fingerprint": "retry-loop", "decision": "Added preflight check"},
                },
            }
        )
        self.assertFalse(r_res["result"]["isError"])
        res_payload = json.loads(r_res["result"]["content"][0]["text"])
        self.assertEqual(res_payload["status"], "resolved")


if __name__ == "__main__":
    unittest.main()
