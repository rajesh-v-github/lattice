"""PDF writer tests: structure, pagination, escaping, tables."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from jarvis.pdf import PdfReport, _sanitize, _wrap


def _read(path: Path) -> bytes:
    return path.read_bytes()


def _check_structure(path: Path) -> None:
    data = _read(path)
    assert data.startswith(b"%PDF-1.4")
    match = re.search(rb"startxref\n(\d+)\n%%EOF", data)
    assert match
    xref_at = int(match.group(1))
    lines = data[xref_at:].split(b"\n")
    count = int(lines[1].split()[1])
    assert count >= 4
    offsets = {}
    for index in range(1, count):
        entry = lines[2 + index]
        offset = int(entry[:10])
        if offset == 0:
            continue
        offsets[index] = offset
        assert data[offset:].split(b" ")[0] == str(index).encode()
    # every stream's declared length matches its payload
    for obj_id, offset in offsets.items():
        body = data[offset:]
        match = re.match(rb"\d+ 0 obj\n<< /Length (\d+) >>\nstream\n", body)
        if match:
            length = int(match.group(1))
            assert len(body[match.end() : match.end() + length]) == length


class PdfWriterTests(unittest.TestCase):
    def test_writes_valid_pdf(self) -> None:
        report = PdfReport("Test", subtitle="subtitle")
        report.h1("Heading")
        report.p("Body text with a parenthesis (and a backslash \\) inside.")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "out.pdf"
            report.save(path)
            _check_structure(path)
            text = _read(path).decode("cp1252")
            assert "Heading" in text
            assert "parenthesis" in text

    def test_pagination(self) -> None:
        report = PdfReport("Long")
        for index in range(1, 41):
            report.h2(f"Section {index}")
            report.p("Some body copy that wraps across a couple of lines. " * 3)
        assert len(report._pages) > 1
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "long.pdf"
            report.save(path)
            _check_structure(path)
            data = _read(path)
            assert data.count(b"/Type /Page /Parent") == len(report._pages)

    def test_content_stays_inside_page(self) -> None:
        report = PdfReport("Bounds")
        for index in range(1, 25):
            report.h2(f"Section {index}")
            report.bullets(["A bullet line that is long enough to wrap onto a second line for testing."] * 2)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bounds.pdf"
            report.save(path)
            data = _read(path).decode("cp1252")
            ys = [float(match) for match in re.findall(r"(?:^|\n)BT /F\d 1[0-9]\.\d+ Tf [^\n]*? [0-9.]+ ([0-9.]+) Td", data)]
            assert ys, "no positioned text found"
            assert min(ys) >= 40, f"text drawn too low: {min(ys)}"

    def test_table_and_footer(self) -> None:
        report = PdfReport("Table test")
        report.table(["A", "B", "C"], [["1", "2", "3"], ["4", "5", "6"]], widths=[1, 2, 1])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "table.pdf"
            report.save(path)
            _check_structure(path)
            data = _read(path).decode("cp1252")
            assert "Page 1 of 1" in data
            assert "A" in data and "6" in data

    def test_escaping(self) -> None:
        report = PdfReport("Escape")
        report.p("(paren) \\ backslash")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "esc.pdf"
            report.save(path)
            _check_structure(path)

    def test_long_word_wraps(self) -> None:
        lines = _wrap("x" * 200, 1.0, 10)
        assert all(len(line) <= 200 for line in lines)
        assert len(lines) > 1


class SanitizeTests(unittest.TestCase):
    def test_winansi_preserved(self) -> None:
        text, degraded = _sanitize("6 – 8 and “quoted”")
        assert not degraded
        assert "–" in text

    def test_unsupported_replaced(self) -> None:
        text, degraded = _sanitize("→")
        assert degraded
        assert "?" in text

    def test_accent_preserved(self) -> None:
        text, degraded = _sanitize("café")
        assert not degraded
        assert "café" in text
