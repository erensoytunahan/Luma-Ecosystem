import shutil
import subprocess
import unittest
from pathlib import Path

python = Path.home() / ".luma-life/tools/suite/bin/python"


class ProjectTools(unittest.TestCase):
    @unittest.skipUnless(
        python.exists()
        and (
            Path("/Applications/Google Chrome.app").exists()
            or shutil.which("google-chrome")
        ),
        "Requires suite environment and Chrome",
    )
    def test_local_project(self):
        subprocess.run(
            [str(python), str(Path(__file__).with_name("suite_smoke.py"))],
            check=True,
            timeout=90,
        )
