"""Minimal, dependency-free PDF report writer.

Produces clean, paginated A4 documents with headings, paragraphs, tables and
footers. It uses the standard Helvetica family, which every PDF reader
renders without embedding fonts — keeping output small and portable.

Text is encoded in WinAnsi; characters outside that set are transliterated
where possible (e.g. accents are folded to ASCII) and otherwise replaced with
a question mark. Health metrics are numeric, so this only affects labels.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

PAGE_W, PAGE_H = 595.28, 841.89
MARGIN_X = 54.0
TOP_Y = PAGE_H - 54.0
BOTTOM_Y = 54.0
CONTENT_W = PAGE_W - 2 * MARGIN_X


# --------------------------------------------------------------- text metrics ---


def _char_width(ch: str, bold: bool) -> float:
    """Approximate Helvetica advance width in em (1/1000 units scaled)."""
    if ch == " ":
        return 0.278
    if ch in "0123456789":
        return 0.556
    if ch in "mwMW@%":
        return 0.833 if not bold else 0.903
    if ch in "iljtfIr.,:;'`|!":
        return 0.278
    if ch in "()[]{}":
        return 0.333
    if ch in "/\\-–—":
        return 0.556
    if ch.isupper():
        return 0.722 if bold else 0.667
    return 0.611 if bold else 0.556


def _text_width(text: str, size: float, bold: bool = False) -> float:
    return sum(_char_width(ch, bold) for ch in text) * size / 1000.0


def _sanitize(text: str) -> tuple[str, bool]:
    """Return (winansi-safe text, degraded flag)."""
    out: list[str] = []
    degraded = False
    for ch in text:
        try:
            ch.encode("cp1252")
            out.append(ch)
            continue
        except UnicodeEncodeError:
            pass
        folded = unicodedata.normalize("NFKD", ch)
        ascii_part = "".join(c for c in folded if ord(c) < 128)
        if ascii_part:
            out.append(ascii_part)
        else:
            out.append("?")
            degraded = True
    return "".join(out), degraded


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(text: str, max_width: float, size: float, bold: bool = False) -> list[str]:
    lines: list[str] = []
    for paragraph in str(text).split("\n"):
        if not paragraph:
            lines.append("")
            continue
        current = ""
        for word in paragraph.split(" "):
            candidate = f"{current} {word}".strip() if current else word
            if _text_width(candidate, size, bold) <= max_width or not current:
                if not current and _text_width(word, size, bold) > max_width:
                    # break an over-long token character by character
                    chunk = ""
                    for ch in word:
                        if _text_width(chunk + ch, size, bold) > max_width and chunk:
                            lines.append(chunk)
                            chunk = ch
                        else:
                            chunk += ch
                    current = chunk
                else:
                    current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


# ------------------------------------------------------------------ primitives ---


@dataclass
class _TextRun:
    text: str
    size: float
    bold: bool = False
    color: tuple[float, float, float] = (0.0, 0.0, 0.0)


@dataclass
class _Row:
    cells: list[_TextRun]
    widths: list[float]


@dataclass
class _Table:
    rows: list[_Row]
    header: bool = False
    col_widths: list[float] = field(default_factory=list)


class PdfReport:
    """Accumulates content and writes a paginated PDF on `save()`."""

    def __init__(self, title: str = "", subtitle: str = "", footer: str = "", heading_font: str = "Helvetica-Bold"):
        self.title = title
        self.subtitle = subtitle
        self.footer = footer or "Jarvis — local report"
        self._pages: list[list[str]] = []
        self._y = 0.0
        self._degraded = False
        self._new_page()

    # ------------------------------------------------------------- layout ---
    def _new_page(self) -> None:
        self._pages.append([])
        self._y = TOP_Y

    def _space_needed(self, height: float) -> bool:
        return self._y - height < BOTTOM_Y + 36

    def _ensure(self, height: float) -> None:
        if self._space_needed(height):
            self._new_page()

    def _ops(self) -> list[str]:
        return self._pages[-1]

    def _put(self, x: float, y: float, run: _TextRun) -> None:
        text, degraded = _sanitize(run.text)
        if degraded:
            self._degraded = True
        self._ops().append(
            f"BT /F{int(run.bold) + 1} {run.size:.2f} Tf "
            f"{run.color[0]:.3f} {run.color[1]:.3f} {run.color[2]:.3f} rg "
            f"{x:.2f} {y:.2f} Td ({_escape(text)}) Tj ET"
        )

    def _draw_line(self, x: float, y: float, run: _TextRun) -> None:
        self._put(x, y, run)

    def _rule(self, x: float, y: float, width: float, thickness: float = 0.6, color=(0.0, 0.0, 0.0)) -> None:
        self._ops().append(
            f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG {thickness:.2f} w "
            f"{x:.2f} {y:.2f} m {x + width:.2f} {y:.2f} l S"
        )

    def _fill(self, x: float, y: float, width: float, height: float, color) -> None:
        self._ops().append(
            f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg "
            f"{x:.2f} {y:.2f} {width:.2f} {height:.2f} re f"
        )

    # -------------------------------------------------------------- content ---
    def h1(self, text: str, space_before: float = 0.0) -> None:
        self._ensure(70)
        self._y -= space_before
        self._put(MARGIN_X, self._y - 14, _TextRun(text, 17, bold=True))
        self._y -= 20
        self._rule(MARGIN_X, self._y, CONTENT_W, 1.2, (0.15, 0.15, 0.15))
        self._y -= 16

    def h2(self, text: str) -> None:
        self._ensure(44)
        self._y -= 12
        self._put(MARGIN_X, self._y - 11, _TextRun(text, 12, bold=True, color=(0.15, 0.15, 0.15)))
        self._y -= 16

    def p(self, text: str, size: float = 10.5, leading: float = 14.5, space_after: float = 6.0,
          indent: float = 0.0, color: tuple[float, float, float] = (0.0, 0.0, 0.0), bold: bool = False):
        lines = _wrap(text, CONTENT_W - indent, size, bold)
        height = len(lines) * leading + space_after
        self._ensure(height)
        for line in lines:
            self._y -= leading
            self._put(MARGIN_X + indent, self._y, _TextRun(line, size, bold=bold, color=color))
        self._y -= space_after

    def bullets(self, items: list[str], size: float = 10.5, leading: float = 14.5, space_after: float = 4.0) -> None:
        for item in items:
            lines = _wrap(item, CONTENT_W - 18, size)
            height = len(lines) * leading + space_after
            self._ensure(height)
            self._y -= leading
            self._put(MARGIN_X + 4, self._y, _TextRun("•", size, color=(0.25, 0.25, 0.25)))
            for index, line in enumerate(lines):
                if index:
                    self._y -= leading
                self._put(MARGIN_X + 18, self._y, _TextRun(line, size))
            self._y -= space_after

    def kv(self, pairs: list[tuple[str, str]], size: float = 10.5, leading: float = 14.5, label_width: float = 110.0) -> None:
        for label, value in pairs:
            lines = _wrap(value, CONTENT_W - label_width - 12, size)
            height = len(lines) * leading
            self._ensure(height + 4)
            self._put(MARGIN_X, self._y - leading + 2, _TextRun(label, size, bold=True, color=(0.2, 0.2, 0.2)))
            for index, line in enumerate(lines):
                if index:
                    self._y -= leading
                self._put(MARGIN_X + label_width, self._y, _TextRun(line, size))
            self._y -= leading + 4

    def table(self, headers: list[str], rows: list[list[str]], widths: list[float] | None = None,
              font_size: float = 9.0, leading: float = 11.5, align_right: set[int] | None = None,
              zebra: bool = True) -> None:
        """Draw a table; `widths` are relative column weights."""
        if not rows and not headers:
            return
        count = len(headers) if headers else len(rows[0])
        align_right = align_right or set()
        if widths:
            total = float(sum(widths))
            col_widths = [w / total * CONTENT_W for w in widths]
        else:
            col_widths = [CONTENT_W / count] * count

        def row_height(cells: list[str]) -> float:
            lines = max(
                len(_wrap(cell, col_widths[i] - 10, font_size)) for i, cell in enumerate(cells)
            )
            return max(1, lines) * leading

        header_pages: set[int] = set()

        def draw(cells: list[str], bold: bool, fill: float | None, is_header: bool = False) -> None:
            if not is_header and headers and (len(self._pages) - 1) not in header_pages:
                draw(headers, True, (0.93, 0.93, 0.93), is_header=True)
            height = row_height(cells)
            self._ensure(height + 2)
            if fill is not None:
                self._fill(MARGIN_X, self._y - height, CONTENT_W, height, fill)
            x = MARGIN_X
            top = self._y
            for index, cell in enumerate(cells):
                lines = _wrap(cell, col_widths[index] - 10, font_size)
                for line_index, line in enumerate(lines):
                    if line_index:
                        self._y -= leading
                    if index in align_right:
                        width = _text_width(line, font_size, bold)
                        self._put(x + col_widths[index] - 6 - width, self._y, _TextRun(line, font_size, bold=bold))
                    else:
                        self._put(x + 5, self._y, _TextRun(line, font_size, bold=bold))
                self._y -= leading
            self._y -= 2
            # cell separators
            self._y = top - height - 2
            x = MARGIN_X
            for index in range(count + 1):
                if index:
                    self._rule(x, self._y + 2, 0.4, color=(0.72, 0.72, 0.72))
                if index < count:
                    x += col_widths[index]
            self._y = top - height - 2
            if is_header:
                header_pages.add(len(self._pages) - 1)

        if headers:
            draw(headers, True, (0.93, 0.93, 0.93), is_header=True)
            self._rule(MARGIN_X, self._y + 2, CONTENT_W, 0.6, color=(0.55, 0.55, 0.55))
        for row_index, row in enumerate(rows):
            fill = (0.975, 0.975, 0.975) if zebra and row_index % 2 else None
            draw(row, False, fill)

    def note(self, text: str, size: float = 8.5, color=(0.35, 0.35, 0.35)) -> None:
        self.p(text, size=size, leading=12, space_after=8, color=color)

    def spacer(self, points: float = 8.0) -> None:
        self._y -= points

    def rule(self) -> None:
        self._ensure(10)
        self._y -= 4
        self._rule(MARGIN_X, self._y, CONTENT_W, 0.5, (0.75, 0.75, 0.75))
        self._y -= 10

    # ---------------------------------------------------------------- output ---
    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not self._pages:
            self._new_page()

        objects: dict[int, str] = {}
        page_ids: list[int] = []
        # 1 = catalog, 2 = page tree, 4-6 = fonts; pages start at 7.
        next_id = 7
        for index, page in enumerate(self._pages):
            page_id = next_id
            content_id = next_id + 1
            next_id += 2
            page_ids.append(page_id)

            content = "\n".join(page)
            total = len(self._pages)
            footer_ops = [
                "0.75 0.75 0.75 RG 0.5 w",
                f"{MARGIN_X:.2f} {BOTTOM_Y - 14:.2f} m {PAGE_W - MARGIN_X:.2f} {BOTTOM_Y - 14:.2f} l S",
                f"BT /F1 8.5 Tf 0.35 0.35 0.35 rg {MARGIN_X:.2f} {BOTTOM_Y - 32:.2f} Td ({_escape(self.footer)}) Tj ET",
                f"BT /F1 8.5 Tf 0.35 0.35 0.35 rg "
                f"{PAGE_W - MARGIN_X - 60:.2f} {BOTTOM_Y - 32:.2f} Td (Page {index + 1} of {total}) Tj ET",
            ]
            if index:
                footer_ops.insert(
                    0,
                    f"BT /F1 8.5 Tf 0.45 0.45 0.45 rg {MARGIN_X:.2f} {PAGE_H - 36:.2f} Td "
                    f"({_escape(self.title)}) Tj ET",
                )
            payload = content + "\n" + "\n".join(footer_ops) + "\n"
            objects[content_id] = f"<< /Length {len(payload.encode('cp1252', 'replace'))} >>\nstream\n" + payload + "endstream"
            objects[page_id] = (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.28 841.89] "
                f"/Resources << /Font << /F1 4 0 R /F2 5 0 R /F3 6 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            )

        objects[1] = "<< /Type /Catalog /Pages 2 0 R >>"
        objects[2] = f"<< /Type /Pages /Kids [{' '.join(f'{pid} 0 R' for pid in page_ids)}] /Count {len(page_ids)} >>"
        objects[4] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        objects[5] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
        objects[6] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique /Encoding /WinAnsiEncoding >>"

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: dict[int, int] = {}
        for obj_id in sorted(objects):
            offsets[obj_id] = len(out)
            out += f"{obj_id} 0 obj\n{objects[obj_id]}\nendobj\n".encode("cp1252", "replace")

        xref_at = len(out)
        count = max(objects) + 1
        out += f"xref\n0 {count}\n".encode("ascii")
        out += b"0000000000 65535 f \n"
        for obj_id in range(1, count):
            if obj_id in offsets:
                out += f"{offsets[obj_id]:010d} 00000 n \n".encode("ascii")
            else:
                out += b"0000000000 65535 f \n"

        out += (
            f"trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n"
        ).encode("ascii")
        path.write_bytes(bytes(out))
        return path

    @property
    def degraded(self) -> bool:
        return self._degraded
