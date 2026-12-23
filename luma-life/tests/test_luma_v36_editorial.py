#!/usr/bin/env python3
"""Unit tests for Luma Editorial read-only anti-slop & evidence linter."""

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


class TestLumaEditorial(unittest.TestCase):
    def test_clean_turkish_and_english_with_citations(self) -> None:
        tr_text = (
            "Deneyde üç farklı sıcaklık seviyesi test edildi. "
            "İlk ölçümde enerji tüketimi %12 azaldı (Yılmaz, 2024). "
            "Sonraki turda ise süre aynı kaldı."
        )
        res_tr = luma_editorial.analyze_text(tr_text, mode="academic", lang="tr")
        self.assertTrue(res_tr["ok"])
        self.assertGreaterEqual(res_tr["score"], 85)
        self.assertEqual(res_tr["verdict"], "clean")
        self.assertEqual(res_tr["counts"]["total"], 0)

        en_text = (
            "We benchmarked the parser on three fixtures. "
            "Memory dropped by 18% after removing the extra copy [1]. "
            "Latency stayed flat across runs."
        )
        res_en = luma_editorial.analyze_text(en_text, mode="academic", lang="en")
        self.assertTrue(res_en["ok"])
        self.assertGreaterEqual(res_en["score"], 85)
        self.assertEqual(res_en["verdict"], "clean")
        self.assertEqual(res_en["counts"]["total"], 0)

    def test_cliches_detected_and_code_blocks_ignored(self) -> None:
        text = (
            "Günümüzün hızla değişen dünyasında veri kalitesi düşüyor.\n"
            "\n"
            "```markdown\n"
            "In today's fast-paced world we delve into code.\n"
            "```\n"
            "\n"
            "This module plays a crucial role in ingestion.\n"
        )
        res = luma_editorial.analyze_text(text, mode="general", lang="auto")
        cliches = [f for f in res["findings"] if f["code"] == "CLICHE_PHRASE"]
        self.assertEqual(len(cliches), 2)
        self.assertEqual(cliches[0]["line"], 1)
        self.assertEqual(cliches[1]["line"], 7)

    def test_robotic_bold_bullets_detected(self) -> None:
        text = (
            "- **Speed:** Fast execution across local folders.\n"
            "- **Safety:** Keeps personal notes offline.\n"
            "- **Simplicity:** Runs without external packages.\n"
        )
        res = luma_editorial.analyze_text(text, mode="general", lang="en")
        codes = [f["code"] for f in res["findings"]]
        self.assertIn("ROBOTIC_LIST_TEMPLATE", codes)

    def test_unsupported_claim_severity_and_citation_pass(self) -> None:
        unsourced = "Araştırmalara göre ekip verimliliği %35 artış gösterdi."
        res_ac = luma_editorial.analyze_text(unsourced, mode="academic", lang="tr")
        claims_ac = [f for f in res_ac["findings"] if f["code"] == "UNSUPPORTED_CLAIM"]
        self.assertEqual(len(claims_ac), 1)
        self.assertEqual(claims_ac[0]["severity"], "high")

        sourced = "Araştırmalara göre ekip verimliliği %35 artış gösterdi [2]."
        res_ok = luma_editorial.analyze_text(sourced, mode="academic", lang="tr")
        claims_ok = [f for f in res_ok["findings"] if f["code"] == "UNSUPPORTED_CLAIM"]
        self.assertEqual(len(claims_ok), 0)

    def test_flat_cadence_detected(self) -> None:
        text = (
            "The system reads the input file and builds a clean index. "
            "The parser checks every record and drops all broken rows quickly. "
            "The worker stores valid entries and updates the local state file. "
            "The runner prints clear metrics and closes the open file handle. "
            "The script exits cleanly without leaving any temp files on disk."
        )
        res = luma_editorial.analyze_text(text, mode="general", lang="en")
        codes = [f["code"] for f in res["findings"]]
        self.assertIn("FLAT_CADENCE", codes)

    def test_analyze_file_rejects_symlink_and_oversized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "report.md"
            real.write_text("Clean note for testing.\n", encoding="utf-8")
            link = root / "link.md"
            os.symlink(real, link)

            with self.assertRaises(ValueError):
                luma_editorial.analyze_file(link)

            with self.assertRaises(ValueError):
                luma_editorial.analyze_file(real, max_bytes=5)

    def test_cli_editorial_check_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            md_file = Path(tmp) / "draft.md"
            md_file.write_text("Studies show adoption rose by 40%.\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = luma_life.main(["editorial", "check", str(md_file), "--mode", "academic", "--json"])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["file"], "draft.md")
            self.assertEqual(payload["counts"]["high"], 1)

    def test_mcp_editorial_tool_and_pii_redaction(self) -> None:
        list_resp = luma_mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertIsNotNone(list_resp)
        tool_names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertIn("luma_editorial_check", tool_names)

        fake_email = "test" + "@" + "example.invalid"
        call_resp = luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "luma_editorial_check",
                    "arguments": {
                        "text": f"In today's fast-paced world contact {fake_email} for 50% details.",
                        "mode": "academic",
                        "lang": "en",
                    },
                },
            }
        )
        self.assertIsNotNone(call_resp)
        self.assertFalse(call_resp["result"]["isError"])
        raw_text = call_resp["result"]["content"][0]["text"]
        self.assertNotIn(fake_email, raw_text)
        self.assertIn("[REDACTED_EMAIL]", raw_text)
        parsed = json.loads(raw_text)
        self.assertTrue(parsed["ok"])
        self.assertGreaterEqual(parsed["counts"]["total"], 1)

    def test_truncated_snippet_redacts_pii_before_slicing(self) -> None:
        fake_email = "ada" + "@" + "example.invalid"
        long_line = "%5 " + ("x" * 76) + " " + fake_email
        res = luma_editorial.analyze_text(long_line, mode="academic", lang="en")
        snippet = res["findings"][0]["snippet"]
        self.assertNotIn("ada@", snippet)
        self.assertNotIn(fake_email, snippet)
        self.assertIn("[REDACTED_EMAIL]", snippet)

    def test_academic_high_never_clean_empty_source_and_dated_stat(self) -> None:
        res_pct = luma_editorial.analyze_text("Oran %35 arttı.", mode="academic", lang="tr")
        self.assertEqual(res_pct["counts"]["high"], 1)
        self.assertNotEqual(res_pct["verdict"], "clean")

        res_empty = luma_editorial.analyze_text("Oran %35 arttı. Kaynak:", mode="academic", lang="tr")
        self.assertEqual(res_empty["counts"]["high"], 1)
        self.assertNotEqual(res_empty["verdict"], "clean")

        res_dated = luma_editorial.analyze_text("2024 yılında 350 kişi katıldı.", mode="academic", lang="tr")
        self.assertEqual(res_dated["counts"]["high"], 1)
        self.assertNotEqual(res_dated["verdict"], "clean")

    def test_inline_max_bytes_and_allowed_root_guard(self) -> None:
        with self.assertRaises(ValueError):
            luma_editorial.analyze_text("a" * 100, max_bytes=20)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "allowed"
            root.mkdir()
            outside = Path(tmp) / "outside.md"
            outside.write_text("Secret note.\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                luma_editorial.analyze_file(outside, allowed_root=root)

            # Parent symlink traversal inside allowed_root must be rejected
            sub_dir = Path(tmp) / "target_dir"
            sub_dir.mkdir()
            (sub_dir / "note.md").write_text("Inside symlink.\n", encoding="utf-8")
            os.symlink(sub_dir, root / "linked")
            with self.assertRaises(ValueError):
                luma_editorial.analyze_file(root / "linked" / "note.md", allowed_root=root)


if __name__ == "__main__":
    unittest.main()
