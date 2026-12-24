#!/usr/bin/env python3
"""Unit tests for non-technical UX: double-click launchers, Writing & Voice web API, UI hygiene."""

from __future__ import annotations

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

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import luma_server  # noqa: E402
import luma_ui  # noqa: E402


SAMPLE_PROSE = (
    "We tested the local script twice. "
    "Both runs completed quickly and stayed well within memory limits across every fixture. "
    "No extra files remained on disk afterward. "
    "However, latency changed slightly when we added a larger index on the second run. "
    "Overall the workflow stayed clear and easy to follow."
)


class TestLumaNonTechUX(unittest.TestCase):
    def test_launchers_exist_and_valid(self) -> None:
        mac_cmd = ROOT_DIR / "Luma-Start.command"
        win_bat = ROOT_DIR / "Luma-Start.bat"
        self.assertTrue(mac_cmd.is_file())
        if os.name != "nt":
            self.assertTrue(os.access(mac_cmd, os.X_OK))
            res = subprocess.run(["bash", "-n", str(mac_cmd)], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, res.stderr)

        self.assertTrue(win_bat.is_file())
        self.assertIn("luma_life.py app", win_bat.read_text(encoding="utf-8"))

        agents_md = ROOT_DIR / "AGENTS.md"
        self.assertTrue(agents_md.is_file())
        self.assertIn("Luma Ecosystem", agents_md.read_text(encoding="utf-8"))

        claude_md = ROOT_DIR / "CLAUDE.md"
        self.assertTrue(claude_md.is_file())
        self.assertIn("@AGENTS.md", claude_md.read_text(encoding="utf-8"))

        mac_inst = ROOT_DIR / "Luma-Install.command"
        self.assertTrue(mac_inst.is_file())
        if os.name != "nt":
            self.assertTrue(os.access(mac_inst, os.X_OK))
            res_inst = subprocess.run(["bash", "-n", str(mac_inst)], capture_output=True, text=True, check=False)
            self.assertEqual(res_inst.returncode, 0, res_inst.stderr)

        win_inst = ROOT_DIR / "Luma-Install.bat"
        self.assertTrue(win_inst.is_file())
        self.assertIn("install.ps1", win_inst.read_text(encoding="utf-8"))

    def test_ui_has_writing_and_quick_cards_without_innerhtml(self) -> None:
        html = luma_ui.render_app_html("tok123")
        self.assertIn('id="writing-voice-card"', html)
        self.assertIn('id="quick-prompts-card"', html)
        self.assertIn("renderLabels", html)
        self.assertIn("Quick Task Cards", html)
        self.assertIn("Writing & Voice", html)
        self.assertNotIn(".innerHTML", html)

    def test_server_editorial_and_voice_routes_require_auth(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_home = os.environ.get("LUMA_LIFE_HOME")
            os.environ["LUMA_LIFE_HOME"] = tmp
            try:
                server, base, token = luma_server.create_server(port=0)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    base = base.rstrip("/")
                    # Unauthenticated GET /api/voice/card -> 403
                    req_unauth = urllib.request.Request(f"{base}/api/voice/card?style=academic")
                    with self.assertRaises(urllib.error.HTTPError) as ctx:
                        urllib.request.urlopen(req_unauth, timeout=5)
                    self.assertEqual(ctx.exception.code, 403)
                    ctx.exception.close()

                    # Unauthenticated POST /api/editorial/check -> 403
                    req_ed_unauth = urllib.request.Request(
                        f"{base}/api/editorial/check",
                        data=json.dumps({"text": "Hello world"}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with self.assertRaises(urllib.error.HTTPError) as ctx2:
                        urllib.request.urlopen(req_ed_unauth, timeout=5)
                    self.assertEqual(ctx2.exception.code, 403)
                    ctx2.exception.close()

                    # Authenticated POST /api/voice/learn
                    headers = {
                        "Content-Type": "application/json",
                        "X-Luma-Token": token,
                        "Origin": base,
                    }
                    req_learn = urllib.request.Request(
                        f"{base}/api/voice/learn",
                        data=json.dumps({"text": SAMPLE_PROSE, "style": "academic", "lang": "en"}).encode("utf-8"),
                        headers=headers,
                        method="POST",
                    )
                    with urllib.request.urlopen(req_learn, timeout=5) as resp:
                        learn_data = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(learn_data["ok"])

                    # Authenticated GET /api/voice/card
                    req_card = urllib.request.Request(
                        f"{base}/api/voice/card?style=academic",
                        headers={"X-Luma-Token": token, "Origin": base},
                    )
                    with urllib.request.urlopen(req_card, timeout=5) as resp:
                        card_data = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(card_data["found"])
                    self.assertIn("academic", card_data["styles"])

                    # Authenticated POST /api/editorial/check
                    req_ed = urllib.request.Request(
                        f"{base}/api/editorial/check",
                        data=json.dumps(
                            {
                                "text": "In today's fast-paced world adoption rose 40%.",
                                "mode": "academic",
                                "lang": "en",
                                "voice_style": "academic",
                            }
                        ).encode("utf-8"),
                        headers=headers,
                        method="POST",
                    )
                    with urllib.request.urlopen(req_ed, timeout=5) as resp:
                        ed_data = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(ed_data["ok"])
                    self.assertGreaterEqual(ed_data["counts"]["total"], 1)
                finally:
                    server.shutdown()
                    server.server_close()
            finally:
                if old_home is None:
                    os.environ.pop("LUMA_LIFE_HOME", None)
                else:
                    os.environ["LUMA_LIFE_HOME"] = old_home


if __name__ == "__main__":
    unittest.main()
