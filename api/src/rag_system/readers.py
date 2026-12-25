"""Extracts the text of the files, as Markdown when the format has a structure."""

import re
from collections.abc import Iterator, Sequence
from pathlib import Path

import docx
import pdfplumber
from docx.table import Table
from docx.text.paragraph import Paragraph
from pdfplumber.page import Page


def read_markdown(path: Path) -> str:
    # Reading as text turns any line ending into \n, which keeps the positions of
    # the evidence valid on every system.
    return path.read_text(encoding="utf-8")


def read_word(path: Path) -> str:
    """Keeps the headings, the lists and the tables, in their order."""
    blocks = [
        format_word_table(block) if isinstance(block, Table) else format_word(block)
        for block in docx.Document(str(path)).iter_inner_content()
    ]
    return "\n\n".join(block for block in blocks if block)


def read_pdf(path: Path) -> str:
    """Keeps the text and the tables. A scanned page has neither."""
    with pdfplumber.open(path) as pdf:
        blocks = [block for page in pdf.pages for block in read_page(page)]
    return "\n\n".join(block for block in blocks if block)


READERS = {".docx": read_word, ".md": read_markdown, ".pdf": read_pdf}


def format_word(paragraph: Paragraph) -> str:
    text = paragraph.text.strip()
    style = (paragraph.style and paragraph.style.name) or ""
    if not text:
        return ""
    if style == "Title":
        return f"# {text}"
    if heading := re.fullmatch(r"Heading (\d)", style):
        return f"{'#' * min(int(heading[1]), 6)} {text}"
    if style.startswith("List"):
        return f"- {text}"
    return text


def format_word_table(table: Table) -> str:
    rows = []
    for row in table.rows:
        # A merged cell comes once per column, and its text is kept only once.
        seen = set()
        cells = []
        for cell in row.cells:
            cells.append("" if cell._tc in seen else cell.text)
            seen.add(cell._tc)
        rows.append(cells)
    return format_table(rows)


def read_page(page: Page) -> Iterator[str]:
    """Goes from top to bottom, so that every table stays in its place."""
    top = 0
    for table in sorted(page.find_tables(), key=lambda table: table.bbox[1]):
        _, table_top, _, table_bottom = table.bbox
        yield read_band(page, top, table_top)
        yield format_table(table.extract())
        top = max(top, table_bottom)
    yield read_band(page, top, page.height)


def read_band(page: Page, top: float, bottom: float) -> str:
    """Reads the text between two heights of a page."""
    if bottom <= top:
        return ""
    return page.crop((0, top, page.width, bottom), strict=False).extract_text().strip()


def format_table(rows: Sequence[Sequence[str | None]]) -> str:
    """Writes a Markdown table. The first row is the header."""
    lines = []
    for row in rows:
        cells = [" ".join((cell or "").split()).replace("|", r"\|") for cell in row]
        if any(cells):
            lines.append(f"| {' | '.join(cells)} |")
    if lines:
        lines.insert(1, f"|{' --- |' * len(rows[0])}")
    return "\n".join(lines)
