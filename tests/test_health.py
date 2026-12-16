"""Health specialist tests (local files only)."""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from jarvis.health import HealthData, HealthSpecialist, build_health_report


class HealthDataTests(unittest.TestCase):
    def test_summarize_csv(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.csv"
            path.write_text(
                "date,metric,value\n"
                "2026-11-01,sleep,6.5\n"
                "2026-11-02,sleep,7.5\n"
                "2026-11-01,steps,8000\n",
                encoding="utf-8",
            )
            summaries = HealthData(path).summarize()
        by_name = {summary.metric: summary for summary in summaries}
        self.assertEqual(by_name["sleep"].count, 2)
        self.assertEqual(by_name["sleep"].change, 1.0)
        self.assertEqual(by_name["steps"].count, 1)

    def test_missing_file(self) -> None:
        with self.assertRaises(FileNotFoundError):
            HealthData("/nonexistent/metrics.csv")


class ReportTests(unittest.TestCase):
    def _write(self, directory: str, rows: str = "") -> str:
        path = Path(directory) / "metrics.csv"
        path.write_text(rows or "date,metric,value\n2026-11-01,sleep,6.5\n2026-11-02,sleep,7.5\n", encoding="utf-8")
        return str(path)

    def test_report_written(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self._write(directory)
            out = Path(directory) / "report.pdf"
            saved = build_health_report(path, out)
            assert saved.exists() and saved.stat().st_size > 500
            data = saved.read_bytes()
            assert data.startswith(b"%PDF-1.4")
            assert b"sleep" in data

    def test_days_filter(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.csv"
            path.write_text(
                "date,metric,value\n2026-01-01,sleep,5\n2026-12-01,sleep,8\n",
                encoding="utf-8",
            )
            out = Path(directory) / "recent.pdf"
            build_health_report(path, out, days=30)
            assert "2026-01-01" not in out.read_bytes().decode("cp1252")
            assert "2026-12-01" in out.read_bytes().decode("cp1252")

    def test_specialist_creates_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self._write(directory)
            out = str(Path(directory) / "report.pdf")
            response = HealthSpecialist().execute(
                f"summarize my sleep in {path} and make a pdf at {out}",
                speak_output=False,
            )
            assert response.ok
            assert response.files and Path(response.files[0]).exists()
            assert "PDF report written" in response.text


class SpecialistTests(unittest.TestCase):
    def test_routing(self) -> None:
        specialist = HealthSpecialist()
        self.assertTrue(specialist.handles("how did I sleep"))
        self.assertTrue(specialist.handles("summarize my steps"))
        self.assertFalse(specialist.handles("what's the weather"))

    def test_file_summary(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.csv"
            path.write_text("date,metric,value\n2026-11-01,sleep,7\n", encoding="utf-8")
            specialist = HealthSpecialist()
            response = specialist.execute(f"summarize {path}", speak_output=False)
        self.assertIn("sleep", response.text)
        self.assertIn("not medical advice", response.text.lower())

    def test_general_guidance_has_disclaimer(self) -> None:
        specialist = HealthSpecialist()
        response = specialist.execute("how much sleep do I need", speak_output=False)
        self.assertIn("7–9 hours", response.text)
        self.assertIn("not medical advice", response.text.lower())

    def test_missing_file_reports_error(self) -> None:
        specialist = HealthSpecialist()
        response = specialist.execute("summarize /tmp/no-such-metrics.csv", speak_output=False)
        self.assertIn("No health data file", response.text)

    def test_unknown_request(self) -> None:
        specialist = HealthSpecialist()
        response = specialist.execute("diagnose my headache", speak_output=False)
        self.assertIn("not medical advice", response.text.lower())


class CliTests(unittest.TestCase):
    def test_health_subcommand_writes_report(self) -> None:
        from jarvis.__main__ import main

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.csv"
            path.write_text("date,metric,value\n2026-12-01,sleep,7\n", encoding="utf-8")
            out = Path(directory) / "report.pdf"
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = main(["health", "--file", str(path), "--out", str(out), "--no-speak"])
            assert code == 0
            assert out.exists()
            assert "PDF written" in buffer.getvalue()


if __name__ == "__main__":
    unittest.main()
