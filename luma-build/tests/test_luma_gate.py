#!/usr/bin/env python3
"""Environment-independent unit tests for luma_gate.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import luma_gate  # noqa: E402


class TestLumaGate(unittest.TestCase):
    def test_detect_stack_node_and_python(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(
                json.dumps({"dependencies": {"react": "^19.0.0"}, "scripts": {"test": "vitest"}}),
                encoding="utf-8",
            )
            (root / "pyproject.toml").write_text("[project]\nname = 'demo'\n", encoding="utf-8")
            info = luma_gate.detect_stack(root)
            self.assertIn("node", info["stacks"])
            self.assertIn("react", info["stacks"])
            self.assertIn("python", info["stacks"])
            self.assertEqual(info["suggested_test"], "npm test")

    def test_scan_repo_clean_and_risky_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("def greet(name: str) -> str:\n    return f'hi {name}'\n", encoding="utf-8")
            clean = luma_gate.scan_repo(root)
            self.assertEqual(clean["findings"], [])
            self.assertEqual(clean["score"], 100)

            (root / "risky.py").write_text(
                "import subprocess\n"
                "def run_cmd(cmd):\n"
                "    # TODO: implement validation\n"
                "    return subprocess.run(cmd, shell=True)\n",
                encoding="utf-8",
            )
            risky = luma_gate.scan_repo(root)
            ids = {f["id"] for f in risky["findings"]}
            self.assertIn("subprocess-shell-true", ids)
            self.assertIn("placeholder-todo", ids)
            self.assertLess(risky["score"], 100)


if __name__ == "__main__":
    unittest.main()
