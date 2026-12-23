#!/usr/bin/env python3
"""Unit tests for Luma R&D bridge (brief, gate-verified propose, review, weekly_rd fix)."""

from __future__ import annotations

import datetime as dt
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

import luma_evolve  # noqa: E402
import luma_friction  # noqa: E402
import luma_life  # noqa: E402
import luma_mcp  # noqa: E402
import luma_memory  # noqa: E402
import luma_profile  # noqa: E402
import luma_rd  # noqa: E402


class TestLumaEvolveRD(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._old_home = os.environ.get("LUMA_LIFE_HOME")
        os.environ["LUMA_LIFE_HOME"] = self._tmp.name
        luma_profile.save_profile(
            {
                "name": "PrivateUserName",
                "language": "en",
                "skill_level": "learner",
                "domain": "biochemistry",
                "tone": "plain",
                "currency": "USD",
                "budget_mode": "balanced",
                "learned_preferences": ["Keep answers short"],
            }
        )

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("LUMA_LIFE_HOME", None)
        else:
            os.environ["LUMA_LIFE_HOME"] = self._old_home
        self._tmp.cleanup()

    def test_weekly_rd_counts_analyze_and_propose_items(self) -> None:
        res = luma_friction.weekly_rd(auto_apply_safe=False)
        self.assertTrue(res["ok"])
        self.assertGreaterEqual(res["proposals_created_count"], 1)

    def test_brief_extracts_signals_excludes_expenses_and_redacts_pii(self) -> None:
        fake_email = "private" + "@" + "example.invalid"
        now_str = luma_memory.now_iso()
        conn = luma_memory.get_conn()
        try:
            conn.execute(
                "INSERT INTO tasks (title, due_date, priority, created_at, project) VALUES (?, ?, ?, ?, ?)",
                ("Review protein assay calibration", "", "normal", now_str, "LabReport"),
            )
            conn.execute(
                "INSERT INTO notes (title, body, tag, created_at, project) VALUES (?, ?, ?, ?, ?)",
                (f"Contact {fake_email}", "SUPER_SECRET_BODY_DO_NOT_LEAK", "assay", now_str, "LabReport"),
            )
            conn.execute(
                "INSERT INTO expenses (month, category, amount, currency, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("2026-12", "SecretRent", 9999.0, "USD", "PrivateExpenseNote", now_str),
            )
            conn.commit()
        finally:
            conn.close()

        brief = luma_rd.build_evolve_brief(days=14)
        self.assertTrue(brief["ok"])
        self.assertIn("assay", brief["top_topics"])
        self.assertEqual(brief["profile_summary"]["domain"], "biochemistry")
        serialized = json.dumps(brief, ensure_ascii=False)
        self.assertNotIn("PrivateUserName", serialized)
        self.assertNotIn("SUPER_SECRET_BODY_DO_NOT_LEAK", serialized)
        self.assertNotIn("SecretRent", serialized)
        self.assertNotIn("PrivateExpenseNote", serialized)
        self.assertNotIn(fake_email, serialized)

    def test_stage_verified_proposal_accepts_clean_and_blocks_pii_or_oversized(self) -> None:
        res = luma_rd.stage_verified_proposal(
            title="Assay Quality Checklist",
            domain="biochemistry",
            kind="rule",
            summary="Verify calibration curve and units before writing results.",
            body="# Assay Quality Checklist\n\n1. Check units.\n2. Verify R-squared.\n",
            rationale="Derived from recent lab notes.",
            slug="assay-quality-rule",
        )
        self.assertTrue(res["ok"])
        self.assertGreaterEqual(res["gate_score"], 90)
        self.assertEqual(res["proposal"]["status"], "pending")

        fake_email = "leak" + "@" + "example.invalid"
        with self.assertRaises(ValueError):
            luma_rd.stage_verified_proposal(
                title="Bad PII Rule",
                domain="general",
                kind="rule",
                summary="Includes email",
                body=f"Send notes to {fake_email}",
            )

        with self.assertRaises(ValueError):
            luma_rd.stage_verified_proposal(
                title="Too Big",
                domain="general",
                kind="rule",
                summary="Exceeds 64 KB",
                body="x" * (luma_rd.MAX_PROPOSAL_BYTES + 10),
            )

        fake_key = "sk-" + "AbCdEfGhIjKlMnOpQrStUvWx"
        with self.assertRaises(ValueError):
            luma_rd.stage_verified_proposal(
                title="Bad Secret Rule",
                domain="general",
                kind="rule",
                summary="Includes credential",
                body=f"token={fake_key}",
            )

    def test_review_applied_upgrades_recommendations(self) -> None:
        now = dt.datetime.now()
        old_ts = (now - dt.timedelta(days=20)).isoformat(timespec="seconds")
        fresh_ts = (now - dt.timedelta(days=2)).isoformat(timespec="seconds")

        def _make_applied(slug: str, applied_at: str, remove_file: bool = False) -> dict:
            p = luma_evolve.propose_upgrade(
                title=f"Rule {slug}",
                domain="general",
                kind="rule",
                summary="Test rule",
                body=f"# {slug}\n\nChecklist.\n",
                slug=slug,
                deterministic_id=True,
            )
            res = luma_evolve.apply_proposal(p["id"])
            prop_path = luma_evolve.inbox_dir() / f"{p['id']}.json"
            data = json.loads(prop_path.read_text(encoding="utf-8"))
            data["applied_at"] = applied_at
            prop_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            if remove_file:
                Path(res["target"]).unlink()
            return data

        _make_applied("fresh-rule", fresh_ts)
        _make_applied("old-clean-rule", old_ts)
        _make_applied("missing-target-rule", old_ts, remove_file=True)
        _make_applied("fix-timeout-loop", old_ts)

        luma_friction.log_friction(
            project="proj",
            fingerprint="timeout-loop",
            session_id="s-after",
            summary="Happened again after rule",
            occurred_at=(now - dt.timedelta(days=1)).isoformat(timespec="seconds"),
        )

        rev = luma_rd.review_applied_upgrades(min_age_days=14, now_iso=now.isoformat(timespec="seconds"))
        self.assertTrue(rev["ok"])
        by_slug = {item["slug"]: item["recommendation"] for item in rev["items"]}
        self.assertEqual(by_slug["fresh-rule"], "wait")
        self.assertEqual(by_slug["old-clean-rule"], "keep")
        self.assertEqual(by_slug["missing-target-rule"], "prune_or_reapply")
        self.assertEqual(by_slug["fix-timeout-loop"], "revise_or_rollback")

    def test_cli_and_mcp_evolve_rd_tools(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_b = luma_life.main(["evolve", "brief", "--days", "14", "--json"])
        self.assertEqual(rc_b, 0)
        self.assertTrue(json.loads(buf.getvalue())["ok"])

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc_r = luma_life.main(["evolve", "review", "--min-days", "14", "--json"])
        self.assertEqual(rc_r, 0)
        self.assertTrue(json.loads(buf2.getvalue())["ok"])

        listed = luma_mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = [t["name"] for t in listed["result"]["tools"]]
        for expected in ("luma_evolve_brief", "luma_evolve_propose", "luma_evolve_review"):
            self.assertIn(expected, names)

        prop_resp = luma_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "luma_evolve_propose",
                    "arguments": {
                        "title": "Lab Citation Rule",
                        "domain": "biochemistry",
                        "kind": "rule",
                        "summary": "Require source tags on protocol changes.",
                        "body": "# Lab Citation Rule\n\nAlways attach a reference link.\n",
                        "slug": "lab-citation-rule",
                    },
                },
            }
        )
        self.assertFalse(prop_resp["result"]["isError"])
        payload = json.loads(prop_resp["result"]["content"][0]["text"])
        self.assertEqual(payload["proposal"]["status"], "pending")

    def test_security_hardening_regressions(self) -> None:
        # 1) NUL byte, multiline summary, oversized title, and PII in domain rejected
        with self.assertRaises(ValueError):
            luma_rd.stage_verified_proposal(
                title="Null test",
                domain="general",
                kind="rule",
                summary="Clean",
                body="hello\x00world",
            )
        with self.assertRaises(ValueError):
            luma_rd.stage_verified_proposal(
                title="YAML injection",
                domain="general",
                kind="skill",
                summary="line1\n---\nline2",
                body="# Safe\n",
            )
        with self.assertRaises(ValueError):
            luma_rd.stage_verified_proposal(
                title="A" * 250,
                domain="general",
                kind="rule",
                summary="Too long title",
                body="# Safe\n",
            )
        fake_email = "dom" + "@" + "example.invalid"
        with self.assertRaises(ValueError):
            luma_rd.stage_verified_proposal(
                title="Domain PII",
                domain=fake_email,
                kind="rule",
                summary="Safe",
                body="# Safe\n",
            )

        # 2) CLI propose routes through the same verification gate (returns exit 2)
        rc_bad = luma_life.main(
            [
                "evolve",
                "propose",
                "--title",
                "CLI PII",
                "--domain",
                "general",
                "--kind",
                "rule",
                "--summary",
                "Bad",
                "--body",
                f"Contact {fake_email}",
            ]
        )
        self.assertEqual(rc_bad, 2)

        # 3) One-off task name does not leak into top_topics
        conn = luma_memory.get_conn()
        try:
            conn.execute(
                "INSERT INTO tasks (title, due_date, priority, created_at, project) VALUES (?, ?, ?, ?, ?)",
                ("UniquePersonNameXYZ", "", "normal", luma_memory.now_iso(), "OneOff"),
            )
            conn.commit()
        finally:
            conn.close()
        brief = luma_rd.build_evolve_brief(days=14)
        self.assertNotIn("uniquepersonnamexyz", brief["top_topics"])

        # 4) apply_proposal refuses to write through a symlinked custom-rules dir
        ext = Path(self._tmp.name) / "external_dir"
        ext.mkdir()
        rules_dir = luma_evolve.state_dir() / "custom-rules"
        if rules_dir.exists():
            import shutil

            shutil.rmtree(rules_dir)
        os.symlink(ext, rules_dir)
        staged = luma_rd.stage_verified_proposal(
            title="Symlink Escape Rule",
            domain="general",
            kind="rule",
            summary="Should fail on symlink dir",
            body="# Safe\n",
            slug="symlink-escape-rule",
        )
        with self.assertRaises(ValueError):
            luma_evolve.apply_proposal(staged["proposal"]["id"])


if __name__ == "__main__":
    unittest.main()
