import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import luma_files  # noqa: E402


class TestLumaFilesCLI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "report.pdf").write_bytes(b"pdf-content-12345")
        (self.root / "report_copy.pdf").write_bytes(b"pdf-content-12345")
        (self.root / "photo.png").write_bytes(b"png-bytes-999")
        (self.root / "budget.xlsx").write_bytes(b"xlsx-bytes-777")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_cli(self, argv: list[str]) -> tuple[int, str]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = luma_files.main(argv)
        return code, buf.getvalue()

    def test_skip_links_and_hidden_subfolders(self):
        hidden = self.root / ".private"
        hidden.mkdir()
        (hidden / "record.txt").write_text("private")
        try:
            (self.root / "alias.txt").symlink_to(hidden / "record.txt")
            (self.root / "Images").symlink_to(hidden, target_is_directory=True)
        except OSError:
            self.skipTest("No permission for symlinks")
        code, report = self.run_cli(["scan", str(self.root), "-r"])
        self.assertEqual(code, 0)
        self.assertNotIn("record.txt", report)
        self.assertNotIn("alias.txt", report)
        from contextlib import redirect_stderr
        with redirect_stderr(io.StringIO()):
            self.assertEqual(self.run_cli(["plan", str(self.root), "--apply"])[0], 2)
        self.assertTrue((self.root / "photo.png").exists())
        self.assertFalse((hidden / "photo.png").exists())

    def test_scan_duplicates_and_plan_apply(self) -> None:
        code, out = self.run_cli(["scan", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("Toplam dosya : 4", out)
        self.assertIn("Documents", out)

        code, out = self.run_cli(["duplicates", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("Kopya grup sayısı     : 1", out)
        self.assertIn("report.pdf", out)
        self.assertIn("report_copy.pdf", out)

        code, out = self.run_cli(["plan", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("dry-run", out)
        self.assertTrue((self.root / "report.pdf").exists())

        code, out = self.run_cli(["plan", str(self.root), "--apply"])
        self.assertEqual(code, 0)
        self.assertIn("4 dosya kategori klasörlerine taşındı", out)
        self.assertTrue((self.root / "Documents" / "report.pdf").exists())
        self.assertTrue((self.root / "Images" / "photo.png").exists())
        self.assertTrue((self.root / "Spreadsheets" / "budget.xlsx").exists())


if __name__ == "__main__":
    unittest.main()
