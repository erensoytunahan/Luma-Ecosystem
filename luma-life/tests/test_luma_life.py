import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import luma_life  # noqa: E402


class TestLumaLifeCLI(unittest.TestCase):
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

    def run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            code = luma_life.main(argv)
        return code, out_buf.getvalue(), err_buf.getvalue()

    def test_tasks_notes_budget_and_brief(self) -> None:
        code, out, _ = self.run_cli(["task", "add", "Uçak biletini kontrol et", "--due", "2026-12-22", "--priority", "high"])
        self.assertEqual(code, 0)
        self.assertIn("Görev eklendi", out)

        code, out, _ = self.run_cli(["note", "add", "Tatil fikri", "--body", "Kaş veya Fethiye", "--tag", "seyahat"])
        self.assertEqual(code, 0)
        self.assertIn("Not kaydedildi", out)

        code, out, _ = self.run_cli(["note", "search", "Fethiye"])
        self.assertEqual(code, 0)
        self.assertIn("Tatil fikri", out)

        code, out, _ = self.run_cli(["budget", "cap", "--amount", "5000", "--currency", "TRY"])
        self.assertEqual(code, 0)
        self.assertIn("5000.00 TRY", out)

        code, out, _ = self.run_cli(["budget", "add", "--amount", "320.5", "--category", "kahve", "--note", "Toplantı"])
        self.assertEqual(code, 0)

        code, out, _ = self.run_cli(["brief"])
        self.assertEqual(code, 0)
        self.assertIn("Uçak biletini kontrol et", out)
        self.assertIn("Tatil fikri", out)
        self.assertIn("320.50 TRY", out)

        code, out, _ = self.run_cli(["task", "done", "1"])
        self.assertEqual(code, 0)

        code, out, _ = self.run_cli(["doctor"])
        self.assertEqual(code, 0)
        self.assertIn("[OK]", out)

    def test_currency_isolation_and_task_count_and_validation(self) -> None:
        for i in range(11):
            code, _, _ = self.run_cli(["task", "add", f"Görev {i + 1}"])
            self.assertEqual(code, 0)

        code, _, _ = self.run_cli(["budget", "add", "--amount", "450", "--category", "market"])
        self.assertEqual(code, 0)
        code, _, _ = self.run_cli(["budget", "cap", "--amount", "1000", "--currency", "USD"])
        self.assertEqual(code, 0)

        code, out, _ = self.run_cli(["brief"])
        self.assertEqual(code, 0)
        self.assertIn("Açık Görevler (11)", out)
        self.assertIn("+1 görev daha", out)
        self.assertIn("Harcanan (USD) : 0.00 USD", out)
        self.assertIn("Diğer (TRY)", out)
        self.assertIn("450.00 TRY", out)

        code, _, err = self.run_cli(["budget", "add", "--amount", "nan", "--category", "test"])
        self.assertEqual(code, 2)
        self.assertIn("[ERR]", err)

        code, _, err = self.run_cli(["task", "add", "Geçersiz tarih", "--due", "2026-99-99"])
        self.assertEqual(code, 2)
        self.assertIn("[ERR]", err)

    def test_project_isolation_and_dashboard(self):
        self.run_cli(["task", "add", "Doğrula", "--project", "A&B"])
        self.run_cli(["note", "add", "Kapsam", "--project", "A&B"])
        for i in range(12):
            self.run_cli(["note", "add", f"Özel {i}", "--project", 'B"><script>'])
        code, out, _ = self.run_cli(["project", "A&B"])
        self.assertEqual(code, 0)
        self.assertIn("Doğrula", out)
        self.assertIn("Kapsam", out)
        self.assertNotIn("Özel", out)
        self.assertEqual(self.run_cli(["project", " "])[0], 2)
        self.run_cli(["dashboard", "--no-open"])
        page = (Path(self._tmp.name) / "dashboard.html").read_text()
        self.assertIn("A&amp;B", page)
        self.assertNotIn('B"><script>', page)
        self.assertIn('>13</div>', page)
        self.assertIn("Limit belirlenmedi", page)

    def test_weekly_seven_dates(self):
        import datetime
        today = datetime.date.today()
        conn = luma_life.get_conn()
        for days in (6, 7):
            date = (today - datetime.timedelta(days=days)).isoformat()
            conn.execute("INSERT INTO tasks(title,created_at,done,completed_at) VALUES(?,?,1,?)",
                         (f"task-{days}", date, date))
        conn.commit()
        conn.close()
        out = self.run_cli(["weekly"])[1]
        self.assertIn("task-6", out)
        self.assertNotIn("task-7", out)

    def test_weekly_report_and_export(self) -> None:
        self.run_cli(["task", "add", "Raporu bitir", "--due", "2020-01-01", "--priority", "high"])
        self.run_cli(["task", "add", "Spor yap"])
        self.run_cli(["task", "done", "2"])
        self.run_cli(["note", "add", "Önemli", "--body", "Yedek al", "--tag", "sistem"])

        code, out, _ = self.run_cli(["weekly", "--save"])
        self.assertEqual(code, 0)
        self.assertIn("Geciken Görevler (1)", out)
        self.assertIn("Rapor kaydedildi", out)

        code, out, _ = self.run_cli(["export", "--format", "json"])
        self.assertEqual(code, 0)
        self.assertIn('"Raporu bitir"', out)

        code, out, _ = self.run_cli(["export", "--format", "md"])
        self.assertEqual(code, 0)
        self.assertIn("# Luma Life Yedeği", out)

    def test_dashboard_html_generation_and_escaping(self) -> None:
        self.run_cli(["task", "add", "<script>alert(1)</script> görev", "--priority", "high"])
        self.run_cli(["note", "add", "Pano Notu", "--body", "İçerik", "--tag", "test"])
        self.run_cli(["budget", "add", "--amount", "250", "--category", "yemek"])

        code, out, _ = self.run_cli(["dashboard", "--no-open"])
        self.assertEqual(code, 0)
        self.assertIn("Kişisel pano oluşturuldu", out)
        dash_file = Path(self._tmp.name) / "dashboard.html"
        self.assertTrue(dash_file.is_file())
        content = dash_file.read_text(encoding="utf-8")
        self.assertIn("Luma Life — Kişisel Pano", content)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", content)
        self.assertNotIn("<script>alert(1)</script>", content)


if __name__ == "__main__":
    unittest.main()
