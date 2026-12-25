import docx
import pytest

from rag_system.readers import format_table, read_pdf, read_word


def write_pdf(path, *pages):
    """Writes the smallest valid PDF. Each page is a list of drawing commands."""
    page_ids = [4 + 2 * index for index in range(len(pages))]
    objects = {
        1: "<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Count {len(pages)} "
        f"/Kids [{' '.join(f'{id} 0 R' for id in page_ids)}] >>",
        3: "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    for id, content in zip(page_ids, pages, strict=True):
        objects[id] = (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {id + 1} 0 R >>"
        )
        objects[id + 1] = f"<< /Length {len(content)} >>\nstream\n{content}\nendstream"

    pdf, offsets = "%PDF-1.4\n", []
    for id in sorted(objects):
        offsets.append(len(pdf))
        pdf += f"{id} 0 obj\n{objects[id]}\nendobj\n"
    entries = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    size = len(objects) + 1
    path.write_text(
        f"{pdf}xref\n0 {size}\n0000000000 65535 f \n{entries}"
        f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{len(pdf)}\n%%EOF",
        newline="\n",
    )


def text_at(x, y, text):
    return f"BT /F1 12 Tf {x} {y} Td ({text}) Tj ET"


def test_word_keeps_its_structure(tmp_path):
    document = docx.Document()
    document.add_heading("Vacuum", level=0)
    document.add_heading("Why", level=2)
    document.add_paragraph("Rows stay on disk.")
    table = document.add_table(rows=2, cols=2)
    for cell, text in zip(table._cells, ["Command", "Lock", "VACUUM", ""], strict=True):
        cell.text = text
    document.add_paragraph("")
    document.add_paragraph("Run it often", style="List Bullet")
    document.save(tmp_path / "a.docx")

    assert read_word(tmp_path / "a.docx") == (
        "# Vacuum\n\n"
        "## Why\n\n"
        "Rows stay on disk.\n\n"
        "| Command | Lock |\n| --- | --- |\n| VACUUM |  |\n\n"
        "- Run it often"
    )


def test_the_text_of_a_merged_cell_is_not_repeated(tmp_path):
    document = docx.Document()
    [first, second] = document.add_table(rows=1, cols=2).rows[0].cells
    first.merge(second).text = "Both"
    document.save(tmp_path / "a.docx")
    assert read_word(tmp_path / "a.docx") == "| Both |  |\n| --- | --- |"


def test_a_pdf_keeps_its_tables_in_their_place(tmp_path):
    cells = ["50 150 80 30 re S", "130 150 80 30 re S"]
    cells += ["50 120 80 30 re S", "130 120 80 30 re S"]
    page = [
        text_at(50, 250, "Before"),
        *cells,
        text_at(60, 160, "Command"),
        text_at(140, 160, "Lock"),
        text_at(60, 130, "VACUUM"),
        text_at(140, 130, "None"),
        text_at(50, 50, "After"),
    ]
    write_pdf(tmp_path / "a.pdf", "\n".join(page), text_at(50, 250, "Next page"))
    assert read_pdf(tmp_path / "a.pdf") == (
        "Before\n\n"
        "| Command | Lock |\n| --- | --- |\n| VACUUM | None |\n\n"
        "After\n\n"
        "Next page"
    )


def test_a_scanned_pdf_has_no_text(tmp_path):
    write_pdf(tmp_path / "a.pdf", "50 50 100 100 re f")
    assert read_pdf(tmp_path / "a.pdf") == ""


@pytest.mark.parametrize(
    ("rows", "table"),
    [
        ([], ""),
        ([[None, " "]], ""),
        ([["a|b", "c\nd"]], "| a\\|b | c d |\n| --- | --- |"),
    ],
)
def test_a_table_is_always_valid_markdown(rows, table):
    assert format_table(rows) == table
