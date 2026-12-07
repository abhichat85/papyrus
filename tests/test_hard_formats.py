"""The documents that break converters in the wild.

Each test here names a specific real-world failure mode. The fixtures come
from `make_hard_fixtures.py`, which explains why each one exists.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from papyrus import Converter, ConvertOptions
from papyrus.ir import Table

HARD = Path(__file__).parent / "fixtures" / "hard"


def pytest_generate_tests(metafunc):  # pragma: no cover - collection hook
    pass


@pytest.fixture(scope="module", autouse=True)
def _fixtures():
    generator = Path(__file__).parent / "make_hard_fixtures.py"
    sources = (generator, Path(__file__).parent.parent / "bench" / "make_long_pdf.py")
    newest = HARD / "financial-12p.pdf"  # written last
    if not newest.exists() or any(newest.stat().st_mtime < s.stat().st_mtime for s in sources):
        subprocess.run([sys.executable, str(generator)], check=True, capture_output=True)


@pytest.fixture(scope="module")
def convert():
    return Converter().convert


def tables(doc):
    return [b.content for b in doc.blocks if isinstance(b.content, Table)]


# ══════════════════════════════════════════════════════════════════════
# Word
# ══════════════════════════════════════════════════════════════════════


def test_merged_cell_value_appears_once_not_across_the_span(convert):
    """python-docx returns one cell object per merged span.

    Reading it naively repeats the value in every column it covers, so a
    merged total of 190 shows up as two separate numbers.
    """
    table = tables(convert(HARD / "merged-cells.docx").document)[0]
    total = next(row for row in table.rows if row[0] == "Total")
    assert total[1].startswith("190")
    assert total[2] == "", f"merged value duplicated across the span: {total}"


def test_sparse_table_keeps_its_shape(convert):
    table = tables(convert(HARD / "merged-cells.docx").document)[1]
    widths = {len(row) for row in table.rows}
    assert len(widths) == 1


def test_list_nesting_depth_survives(convert):
    """Word's template defines List Bullet 2 and 3; deeper levels fall back."""
    markdown = convert(HARD / "deep-lists.docx").markdown
    assert "- Level 1 bullet" in markdown
    assert "  - Level 2 bullet" in markdown
    assert "    - Level 3 bullet" in markdown
    assert markdown.count("Level 4 bullet") == 1, "paragraph emitted twice"


def test_ordered_and_unordered_lists_do_not_merge(convert):
    doc = convert(HARD / "deep-lists.docx").document
    lists = [b for b in doc.blocks if b.type == "list"]
    kinds = {bool(b.metadata.get("ordered")) for b in lists}
    assert kinds == {True, False}, "ordered and bullet lists collapsed into one"


def test_non_latin_scripts_survive_intact(convert):
    result = convert(HARD / "unicode.docx")
    for token in ("多言語", "العربية", "Ελληνικά", "Кириллица", "🚀"):
        assert token in result.markdown, f"lost {token}"


def test_cjk_table_headers_are_promoted(convert):
    table = tables(convert(HARD / "unicode.docx").document)[0]
    assert table.header == ["列 1", "列 2"]


# ── the injection class ──────────────────────────────────────────────


def test_a_paragraph_of_backticks_cannot_open_a_code_fence(convert):
    """Document text that is itself Markdown must not become structure.

    A paragraph reading ``` would otherwise fence off the entire rest of
    the document.
    """
    body = convert(HARD / "injection.docx").markdown.split("---", 2)[2]
    assert "\\```" in body, "a bare ``` paragraph was left unescaped"
    # Nothing after it may be swallowed into a code block.
    assert "fake | table" in body


def test_a_paragraph_of_dashes_cannot_become_a_rule_or_frontmatter(convert):
    body = convert(HARD / "injection.docx").markdown.split("---", 2)[2]
    assert "\\---" in body


def test_a_paragraph_that_looks_like_a_table_row_is_escaped(convert):
    body = convert(HARD / "injection.docx").markdown.split("---", 2)[2]
    assert "\\| fake | table |" in body


def test_a_pipe_inside_a_real_table_cell_is_escaped(convert):
    markdown = convert(HARD / "injection.docx").markdown
    assert "col \\| with pipe" in markdown


def test_inline_emphasis_is_not_over_escaped(convert):
    """Escaping is for line starts only — inline syntax stays readable."""
    markdown = convert(HARD / "injection.docx").markdown
    assert "and *stars*." in markdown


# ══════════════════════════════════════════════════════════════════════
# Excel
# ══════════════════════════════════════════════════════════════════════


def test_dates_render_as_dates_not_serial_numbers(convert):
    markdown = convert(HARD / "hard.xlsx").markdown
    assert "2026-01-15" in markdown
    assert "45000" not in markdown  # the Excel serial for that date


def test_a_datetime_keeps_its_time_component(convert):
    assert "2026-02-20T14:30:00" in convert(HARD / "hard.xlsx").markdown


def test_currency_and_percent_formats_are_honoured(convert):
    markdown = convert(HARD / "hard.xlsx").markdown
    assert "$1,234.50" in markdown
    assert "7.5%" in markdown
    assert "-$890" in markdown


def test_blank_rows_split_a_sheet_into_separate_tables(convert):
    doc = convert(HARD / "hard.xlsx").document
    mixed = [b for b in doc.blocks if isinstance(b.content, Table)]
    assert len(mixed) >= 3, "regions separated by blank rows were merged"


def test_uncached_formula_results_are_explained_not_silently_dropped(convert):
    """A workbook written by a script has no cached values at all."""
    warnings = convert(HARD / "hard.xlsx").warnings
    assert any("Formula results are missing" in w for w in warnings)
    assert any("Formulas" in w for w in warnings)


def test_a_clean_workbook_does_not_get_the_formula_warning(convert):
    warnings = convert(Path(__file__).parent / "fixtures" / "sample.xlsx").warnings
    assert not any("Formula results" in w for w in warnings)


def test_a_wide_sheet_stays_rectangular(convert):
    wide = next(t for t in tables(convert(HARD / "hard.xlsx").document) if (t.header or [""])[0] == "col1")
    assert len(wide.header) == 39
    assert all(len(row) == 39 for row in wide.rows)


# ══════════════════════════════════════════════════════════════════════
# PowerPoint
# ══════════════════════════════════════════════════════════════════════


def test_shapes_are_read_top_to_bottom_not_in_insertion_order(convert):
    """The bottom box was added to the slide first."""
    markdown = convert(HARD / "hard.pptx").markdown
    top = markdown.index("sits at the top")
    bottom = markdown.index("sits at the bottom")
    assert top < bottom


def test_side_by_side_boxes_read_left_then_right(convert):
    markdown = convert(HARD / "hard.pptx").markdown
    assert markdown.index("Left column") < markdown.index("Right column")


def test_an_empty_slide_still_gets_a_page_marker(convert):
    doc = convert(HARD / "hard.pptx").document
    assert len([b for b in doc.blocks if b.type == "page_break"]) == 4


# ══════════════════════════════════════════════════════════════════════
# PDF
# ══════════════════════════════════════════════════════════════════════


def test_two_columns_are_not_interleaved_line_by_line(convert):
    """The failure mode is 'The first column begins here and / The second
    column continues the' — alternating between columns every line."""
    doc = convert(HARD / "two-column.pdf").document
    paragraphs = [str(b.content) for b in doc.blocks if b.type == "paragraph"]
    left = next((p for p in paragraphs if "first column" in p), "")
    assert "continues for several lines" in left
    assert "second column" not in left


def test_a_rotated_page_still_yields_its_text(convert):
    markdown = convert(HARD / "two-column.pdf").markdown
    assert "Rotated content heading" in markdown
    assert "Body text on a rotated page" in markdown


def test_a_scanned_pdf_says_so_instead_of_returning_nothing(convert):
    result = convert(HARD / "scanned.pdf")
    assert any("scanned" in w.lower() for w in result.warnings)
    assert any("OCR" in w for w in result.warnings)


# ══════════════════════════════════════════════════════════════════════
# Text-shaped formats
# ══════════════════════════════════════════════════════════════════════


def test_bom_crlf_and_semicolons_are_all_handled(convert):
    result = convert(HARD / "bom-crlf.csv")
    table = tables(result.document)[0]
    assert (table.header or [])[:3] == ["name", "note", "amount"]
    assert "﻿" not in result.markdown, "byte-order mark leaked into the output"


def test_an_overlong_row_keeps_its_extra_field(convert):
    """One row has a fourth value. Dropping it would be quiet data loss, so
    the table widens and the header gains an empty cell instead."""
    table = tables(convert(HARD / "bom-crlf.csv").document)[0]
    assert any("extra" in cell for row in table.rows for cell in row)


def test_a_quoted_newline_stays_inside_its_cell(convert):
    markdown = convert(HARD / "bom-crlf.csv").markdown
    assert "line one<br>line two" in markdown


def test_ragged_rows_do_not_break_the_table(convert):
    table = tables(convert(HARD / "bom-crlf.csv").document)[0]
    widths = {len(row) for row in table.rows}
    assert len(widths) == 1


def test_latin1_bytes_decode_without_replacement_characters(convert):
    markdown = convert(HARD / "latin1.csv").markdown
    assert "Zürich" in markdown
    assert "René" in markdown
    assert "�" not in markdown


def test_an_all_text_header_row_is_promoted(convert):
    """csv.Sniffer misses a header when every column is text (it compares
    types); a first row of distinct, non-empty text cells is a header."""
    assert tables(convert(HARD / "latin1.csv").document)[0].header == ["name", "city"]


@pytest.mark.parametrize(
    ("name", "data", "header"),
    [
        ("short.csv", b"a,b\nhello world,another thing\nmore text,yet more\n", ["a", "b"]),
        ("people.tsv", "name\tcity\nRené\tZürich\nAnna\tOslo\n".encode(), ["name", "city"]),
        ("sniffed.csv", b"id,score\n1,10\n2,20\n3,30\n", ["id", "score"]),
        # A numeric first row is data, not a header.
        ("numbers.csv", b"1,2,3\n4,5,6\n7,8,9\n", None),
        ("figures.csv", b"Revenue,100,200\nEBITDA,9,21\nCapex,4,5\n", None),
        # A first row with an empty cell is left to the sniffer.
        ("blank.csv", b"name,,city\nAnn,x,Oslo\nBo,y,Rome\n", None),
    ],
)
def test_csv_header_detection_both_ways(convert_bytes, name, data, header):
    assert tables(convert_bytes(data, name).document)[0].header == header


def test_a_single_column_csv_is_still_a_table(convert):
    doc = convert(HARD / "single-column.csv").document
    assert any(isinstance(b.content, Table) for b in doc.blocks)


def test_deeply_nested_json_becomes_nested_headings(convert):
    markdown = convert(HARD / "deep.json").markdown
    assert "レベル1" in markdown
    assert "bottom" in markdown
    assert "###" in markdown


def test_a_mixed_json_array_does_not_become_a_broken_table(convert):
    """[{a:1}, {b:2}, "string", 42, null, true] is not tabular."""
    markdown = convert(HARD / "deep.json").markdown
    assert "42" in markdown


def test_malformed_html_still_yields_its_content(convert):
    markdown = convert(HARD / "messy.html").markdown
    assert "Second paragraph" in markdown
    assert "Trailing text" in markdown
    assert "&amp;" not in markdown, "entities should be decoded"


def test_nested_html_tables_do_not_produce_a_ragged_table(convert):
    for table in tables(convert(HARD / "messy.html").document):
        widths = {len(row) for row in table.rows}
        assert len(widths) <= 1


def test_html_definition_lists_survive(convert):
    markdown = convert(HARD / "messy.html").markdown
    assert "Term" in markdown and "Definition" in markdown


def test_existing_frontmatter_is_recorded_not_duplicated(convert):
    result = convert(HARD / "with-frontmatter.md")
    assert result.document.metadata["source_frontmatter"]["title"] == "Existing Doc"
    assert result.markdown.count("# Existing Doc") == 1


def test_a_repetitive_log_converts_without_blowing_up(convert):
    result = convert(HARD / "server.log")
    assert result.document.word_count > 100


def test_whitespace_only_file_warns_rather_than_raising(convert):
    result = convert(HARD / "whitespace.txt")
    assert result.warnings
    assert result.document.blocks == []


def test_a_mixed_archive_converts_every_readable_member(convert):
    result = convert(HARD / "mixed.zip", ConvertOptions(chunk=False))
    markdown = result.markdown
    assert "Top level readme" in markdown
    assert "alpha" in markdown
    assert "def main()" in markdown
    assert "Quarterly Web Page" in markdown
    assert "Body text of the page" in markdown


def test_a_nested_archive_is_converted_not_skipped(convert):
    assert "One level down" in convert(HARD / "mixed.zip").markdown


def test_a_binary_member_is_reported_not_dumped(convert):
    markdown = convert(HARD / "mixed.zip").markdown
    assert "binary.dat" in markdown
    assert "\x00" not in markdown


def test_an_audio_member_is_listed_not_converted(convert_bytes):
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("notes.txt", "Meeting notes.")
        z.writestr("recording.mp3", b"ID3\x04\x00\x00\x00\x00\x00\x00" + bytes(512))
    result = convert_bytes(buffer.getvalue(), "meeting.zip")
    assert "Meeting notes." in result.markdown
    assert "recording.mp3" in result.markdown and "Not converted" in result.markdown


# ── found by the public corpus (bench/corpus.json) ───────────────────


def _workbook_with_chartsheet() -> bytes:
    import io

    import openpyxl
    from openpyxl.chart import BarChart, Reference

    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Data"
    for row in [("Quarter", "Sales"), ("Q1", 8.2), ("Q2", 3.2)]:
        sheet.append(row)
    chart = BarChart()
    chart.add_data(Reference(sheet, min_col=2, min_row=1, max_row=3), titles_from_data=True)
    book.create_chartsheet("Chart").add_chart(chart)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def test_a_chart_sheet_does_not_sink_the_whole_workbook():
    # Apache POI's WithChartSheet.xlsx: openpyxl's Chartsheet has no rows,
    # and the whole conversion used to fail on it.
    from papyrus import convert_bytes

    result = convert_bytes(_workbook_with_chartsheet(), "book.xlsx")
    tables = [b for b in result.document.blocks if isinstance(b, Table) or b.type == "table"]
    assert tables, "the data sheet must still convert"
    assert "Q1" in result.markdown
    assert any("Chart" in w for w in result.document.warnings)


def test_chart_values_drop_float_noise():
    from papyrus.parsers.office import _number

    assert _number(8.200000000000001) == "8.2"
    assert _number(3.0) == "3"
    assert _number(1234567.5) == "1234567.5"
    assert _number(None) == ""
    assert _number("n/a") == "n/a"


def test_stacked_pdf_rows_are_split_back_into_rows():
    # Borderless academic tables (Attention Is All You Need, Table 4) come
    # out of the table finder as one row per group, lines stacked in cells.
    from papyrus.parsers.pdf import _unstack_rows

    rows = [
        ["Parser", "Training", "F1"],
        ["Vinyals [37]\nPetrov [29]", "WSJ only\nWSJ only", "88.3\n90.4"],
        ["Transformer", "WSJ only", "91.3"],
    ]
    assert _unstack_rows(rows) == [
        ["Parser", "Training", "F1"],
        ["Vinyals [37]", "WSJ only", "88.3"],
        ["Petrov [29]", "WSJ only", "90.4"],
        ["Transformer", "WSJ only", "91.3"],
    ]


def test_wrapped_prose_cells_are_not_split():
    from papyrus.parsers.pdf import _unstack_rows

    rows = [["Term", "Meaning"], ["Net retention\nrate", "Revenue kept from\nexisting customers"]]
    assert _unstack_rows(rows) == rows


def test_uneven_stacks_are_left_alone():
    from papyrus.parsers.pdf import _unstack_rows

    rows = [["Layer", "Cost"], ["Self-Attention\nRecurrent", "O(1)\nO(n)\nO(log n)"]]
    assert _unstack_rows(rows) == rows


# ── found by the benchmark against MarkItDown and Docling (bench/) ──


def _pdf_bytes(build) -> bytes:
    import pymupdf

    doc = pymupdf.open()
    build(doc.new_page())
    return doc.tobytes()


def test_spaces_that_are_their_own_spans_are_kept():
    # BERT (arXiv 1810.04805) sets each space as its own span. Dropping
    # whitespace-only spans ran every word together: "Weintroduceanew".
    from papyrus import convert_bytes

    def build(page):
        x = 72
        for word in ["We", "introduce", "a", "new", "language", "model."]:
            page.insert_text((x, 100), word, fontsize=11, fontname="helv")
            x += pymupdf_width(word, 11)
            page.insert_text((x, 100), " ", fontsize=11, fontname="tiro")
            x += 3.5

    markdown = convert_bytes(_pdf_bytes(build), "spans.pdf").markdown
    assert "We introduce a new language model." in markdown


def pymupdf_width(text: str, size: float) -> float:
    import pymupdf

    return pymupdf.get_text_length(text, fontname="helv", fontsize=size)


def test_multi_paragraph_columns_read_left_column_first():
    # Real papers have several blocks per column; sorting blocks top to
    # bottom across the page alternated between the columns.
    from papyrus import convert_bytes

    def build(page):
        page.insert_text((72, 60), "A Paper Title Across Both Columns", fontsize=16, fontname="hebo")
        for i, y in enumerate((120, 260, 400)):
            left = f"Left paragraph {i + 1} sits in the first column and ends here."
            right = f"Right paragraph {i + 1} sits in the second column and ends here."
            page.insert_textbox((72, y, 290, y + 110), left, fontsize=10)
            page.insert_textbox((320, y + 20, 540, y + 130), right, fontsize=10)

    markdown = convert_bytes(_pdf_bytes(build), "columns.pdf").markdown
    order = [markdown.index(f"{side} paragraph {i}") for side in ("Left", "Right") for i in (1, 2, 3)]
    assert order == sorted(order), markdown


def test_words_broken_across_lines_are_rejoined():
    from papyrus import convert_bytes

    def build(page):
        page.insert_text((72, 100), "We introduce a new language representa-", fontsize=11)
        page.insert_text((72, 114), "tion model called the reader.", fontsize=11)

    markdown = convert_bytes(_pdf_bytes(build), "hyphen.pdf").markdown
    assert "language representation model" in markdown


def test_word_tracked_insertions_and_content_controls_are_read():
    # Apache POI form_footnotes.docx keeps its form text inside tracked
    # insertions (<w:ins>); only direct runs were read, so it vanished.
    import io

    import docx
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    from papyrus import convert_bytes

    document = docx.Document()
    paragraph = document.add_paragraph("Kept before. ")
    paragraph._p.append(
        parse_xml(
            f"<w:ins {nsdecls('w')} w:id='1' w:author='a'>"
            "<w:r><w:t xml:space='preserve'>Inserted text. </w:t></w:r></w:ins>"
        )
    )
    paragraph._p.append(
        parse_xml(
            f"<w:del {nsdecls('w')} w:id='2' w:author='a'>"
            "<w:r><w:delText>Deleted text.</w:delText></w:r></w:del>"
        )
    )
    paragraph._p.append(
        parse_xml(
            f"<w:sdt {nsdecls('w')}><w:sdtContent><w:r><w:t>Control text.</w:t></w:r></w:sdtContent></w:sdt>"
        )
    )
    buffer = io.BytesIO()
    document.save(buffer)

    markdown = convert_bytes(buffer.getvalue(), "tracked.docx").markdown
    assert "Kept before. Inserted text. Control text." in markdown
    assert "Deleted text" not in markdown


# ── engine weak spots from bench/RESULTS.md ──────────────────────────

_CHART_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"
              xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
  <c:chart>
    <c:title><c:tx><c:rich><a:p><a:r><a:t>Quarterly sales</a:t></a:r></a:p></c:rich></c:tx></c:title>
    <c:plotArea><c:barChart>
      <c:ser>
        <c:tx><c:strRef><c:strCache><c:pt idx="0"><c:v>2024</c:v></c:pt></c:strCache></c:strRef></c:tx>
        <c:cat><c:strRef><c:strCache>
          <c:pt idx="0"><c:v>Q1</c:v></c:pt><c:pt idx="1"><c:v>Q2</c:v></c:pt>
        </c:strCache></c:strRef></c:cat>
        <c:val><c:numRef><c:numCache>
          <c:pt idx="0"><c:v>4.3</c:v></c:pt><c:pt idx="1"><c:v>2.5000000000000004</c:v></c:pt>
        </c:numCache></c:numRef></c:val>
      </c:ser>
      <c:ser>
        <c:tx><c:v>2025</c:v></c:tx>
        <c:val><c:numRef><c:numCache><c:pt idx="0"><c:v>5</c:v></c:pt><c:pt idx="1"><c:v>6</c:v></c:pt></c:numCache></c:numRef></c:val>
      </c:ser>
    </c:barChart></c:plotArea>
  </c:chart>
</c:chartSpace>"""


def _docx_with_chart() -> bytes:
    import io

    import docx
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.opc.packuri import PackURI
    from docx.opc.part import Part
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    document = docx.Document()
    document.add_paragraph("Before the chart.")
    holder = document.add_paragraph()
    part = Part(
        PackURI("/word/charts/chart1.xml"),
        "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
        _CHART_XML.encode(),
        document.part.package,
    )
    rel_id = holder.part.relate_to(part, RT.CHART)
    holder._p.append(
        parse_xml(
            f"<w:r {nsdecls('w')} xmlns:a='http://schemas.openxmlformats.org/drawingml/2006/main'"
            " xmlns:c='http://schemas.openxmlformats.org/drawingml/2006/chart'"
            " xmlns:r='http://schemas.openxmlformats.org/officeDocument/2006/relationships'>"
            "<w:drawing><a:graphic><a:graphicData uri='http://schemas.openxmlformats.org/drawingml/2006/chart'>"
            f"<c:chart r:id='{rel_id}'/></a:graphicData></a:graphic></w:drawing></w:r>"
        )
    )
    document.add_paragraph("After the chart.")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_word_charts_become_tables_in_place():
    from papyrus import convert_bytes

    result = convert_bytes(_docx_with_chart(), "chart.docx")
    tables = [b for b in result.document.blocks if b.type == "table"]
    assert len(tables) == 1
    markdown = result.markdown
    assert "| Category | 2024 | 2025 |" in markdown
    assert "| Q1 | 4.3 | 5 |" in markdown
    assert "| Q2 | 2.5 | 6 |" in markdown  # float noise trimmed
    assert "Quarterly sales" in markdown
    assert markdown.index("Before the chart") < markdown.index("| Q1") < markdown.index("After the chart")


def test_chart_date_categories_show_as_dates():
    from papyrus.parsers.office import _chart_xml_table

    xml = _CHART_XML.replace(
        '<c:strRef><c:strCache>\n          <c:pt idx="0"><c:v>Q1</c:v></c:pt><c:pt idx="1"><c:v>Q2</c:v></c:pt>\n        </c:strCache></c:strRef>',
        "<c:numRef><c:numCache><c:formatCode>m/d/yyyy</c:formatCode>"
        '<c:pt idx="0"><c:v>37261</c:v></c:pt><c:pt idx="1"><c:v>37262</c:v></c:pt></c:numCache></c:numRef>',
    )
    rows = _chart_xml_table(xml.encode()).content.rows
    assert [row[0] for row in rows] == ["2002-01-05", "2002-01-06"]


def test_excel_cell_comments_are_kept_with_their_sheet():
    import io

    import openpyxl
    from openpyxl.comments import Comment

    from papyrus import convert_bytes

    book = openpyxl.Workbook()
    first = book.active
    first.title = "Budget"
    first.append(["Item", "Cost"])
    first.append(["Rent", 1200])
    first["B2"].comment = Comment("Includes service charge", "Ada")
    second = book.create_sheet("Notes")
    second.append(["Plain"])
    second["A1"].comment = Comment("Check with finance", "Lin")
    buffer = io.BytesIO()
    book.save(buffer)

    markdown = convert_bytes(buffer.getvalue(), "budget.xlsx").markdown
    assert "Includes service charge" in markdown and "Ada" in markdown
    assert "Check with finance" in markdown
    # Each comment sits under its own sheet, after that sheet's data.
    assert (
        markdown.index("Sheet: Budget")
        < markdown.index("Includes service charge")
        < markdown.index("Sheet: Notes")
    )


def test_spreadsheets_show_displayed_values_unless_stored_values_are_asked_for():
    import io

    import openpyxl

    from papyrus import ConvertOptions, convert_bytes

    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(["Rate", "Price"])
    sheet.append([0.05, 1234.5])
    sheet["A2"].number_format = "0%"
    sheet["B2"].number_format = '"$"#,##0.00'
    buffer = io.BytesIO()
    book.save(buffer)
    data = buffer.getvalue()

    displayed = convert_bytes(data, "rates.xlsx").markdown
    assert "| 5% |" in displayed

    stored = convert_bytes(data, "rates.xlsx", ConvertOptions(spreadsheet_values="stored")).markdown
    assert "| 0.05 | 1234.5 |" in stored


def test_outline_headings_are_found_when_split_across_lines():
    # GPT-3 sets "2.2" and "Training Dataset" on separate lines; IRS Pub 15
    # wraps long headings and starts them "2. Who Are…" like a list item.
    import pymupdf

    from papyrus import convert_bytes

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 80), "2.2", fontsize=11, fontname="hebo")
    page.insert_text((72, 96), "Training Dataset", fontsize=11, fontname="hebo")
    page.insert_text((72, 120), "Datasets for language models have grown quickly.", fontsize=10)
    page.insert_text((72, 160), "2. Who Are Employees?", fontsize=10)
    page.insert_text((72, 180), "Generally, employees are defined under common law.", fontsize=10)
    page.insert_text((72, 220), "Business Owned and Operated by", fontsize=10)
    page.insert_text((72, 234), "Spouses", fontsize=10)
    page.insert_text((72, 254), "If you and your spouse jointly own a business.", fontsize=10)
    doc.set_toc(
        [
            [1, "2.2 Training Dataset", 1],
            [1, "2. Who Are Employees?", 1],
            [2, "Business Owned and Operated by Spouses", 1],
        ]
    )
    result = convert_bytes(doc.tobytes(), "outline.pdf")
    headings = [(b.level, str(b.content)) for b in result.document.blocks if b.type == "heading"]
    assert (1, "2.2 Training Dataset") in headings
    assert (1, "2. Who Are Employees?") in headings
    assert (2, "Business Owned and Operated by Spouses") in headings
    assert not any(b.type == "list" for b in result.document.blocks)


def test_a_page_sized_table_that_drops_its_text_is_read_as_text():
    # IRS Form 1040: table detection takes the whole form as one 36x27
    # "table" covering 86% of the page whose cells keep only 55% of the
    # words in it; the rest was excluded from the text pass and lost.
    from papyrus.parsers.pdf import _keep_table

    words = " ".join(f"word{i}" for i in range(40))
    most = [[" ".join(f"word{i}" for i in range(36))]]
    half = [[" ".join(f"word{i}" for i in range(20))]]
    assert not _keep_table(words, half, page_share=0.86)  # layout grid: read as text
    assert _keep_table(words, most, page_share=0.86)  # keeps 90%: a real full-page table
    assert _keep_table(words, half, page_share=0.25)  # small table with awkward cells stays
    assert _keep_table("a b c", [["a"]], page_share=0.9)  # too little text to judge


# ══════════════════════════════════════════════════════════════════════
# The support matrix's own fixtures (EPUB, XML, a long financial PDF)
# ══════════════════════════════════════════════════════════════════════


def test_epub_keeps_chapters_headings_and_table(convert, fixtures):
    r = convert(fixtures / "hard" / "book.epub")
    assert r.document.title == "Field Notes"
    assert "# Chapter One" in r.markdown or "## Chapter One" in r.markdown
    assert "| Station | Reading |" in r.markdown


def _epub(chapter_body: str, members: dict[str, bytes]) -> bytes:
    """A one-chapter EPUB at OEBPS/text/ch1.xhtml, with `members` added beside it."""
    import io
    import zipfile

    opf = (
        '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Pictures</dc:title></metadata>'
        '<manifest><item id="ch1" href="text/ch1.xhtml" media-type="application/xhtml+xml"/></manifest>'
        '<spine><itemref idref="ch1"/></spine></package>'
    )
    container = (
        '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf"/></rootfiles></container>'
    )
    chapter = (
        '<html xmlns="http://www.w3.org/1999/xhtml"><head><title>One</title></head>'
        f"<body><h1>One</h1>{chapter_body}</body></html>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container)
        z.writestr("OEBPS/content.opf", opf)
        z.writestr("OEBPS/text/ch1.xhtml", chapter)
        for name, data in members.items():
            z.writestr(name, data)
    return buffer.getvalue()


def _photo() -> bytes:
    """A PNG over `min_asset_bytes`, so it is kept."""
    import io
    import random

    from PIL import Image

    buffer = io.BytesIO()
    Image.frombytes("RGB", (40, 40), random.Random(7).randbytes(40 * 40 * 3)).save(buffer, "PNG")
    return buffer.getvalue()


def test_epub_image_is_extracted_and_linked_where_it_is_written():
    photo = _photo()
    data = _epub(
        '<p>Before.</p><p><img src="../images/map.png" alt="Map"/></p>'
        '<p>See <img src="../images/map.png" alt="the map"/> here.</p>',
        {"OEBPS/images/map.png": photo},
    )
    r = Converter().convert_bytes(data, "book.epub")
    assert [(a.filename, a.data) for a in r.document.assets] == [("img-001-map.png", photo)]
    block = next(b for b in r.document.blocks if b.type == "image")
    assert block.content == "Map"
    assert block.metadata == {"src": "assets/img-001-map.png", "asset_id": "img-001"}
    assert r.markdown.index("Before.") < r.markdown.index("![Map](assets/img-001-map.png)")
    assert "See ![the map](assets/img-001-map.png) here." in r.markdown
    assert "../images" not in r.markdown


@pytest.mark.parametrize(
    "members, limits",
    [
        ({}, {}),  # the image is not in the archive
        ({"OEBPS/images/map.png": b"\x89PNG tiny"}, {}),  # a spacer, under min_asset_bytes
        ({"OEBPS/images/map.png": b"\0" * 3_000_000}, {"max_file_bytes": 1_000_000}),  # too large
    ],
    ids=["missing", "tiny", "too-large"],
)
def test_epub_image_that_is_not_kept_leaves_no_dangling_link(members, limits):
    from papyrus.config import Limits

    data = _epub(
        '<div><img src="../images/map.png" alt="Map of the stations"/></div>'
        '<p>See <img src="../images/map.png" alt="the map"/> here.</p>'
        '<p><img src="../images/map.png"/></p>',
        members,
    )
    r = Converter().convert_bytes(data, "book.epub", ConvertOptions(limits=Limits(**limits)))
    assert not r.document.assets
    assert "map.png" not in r.markdown
    # The same rendering as an image Papyrus does not keep in placeholder mode.
    assert "`[image: Map of the stations]`" in r.markdown
    assert "See the map here." in r.markdown
    assert "`[image]`" in r.markdown


def test_epub_images_follow_the_image_mode():
    data = _epub('<p><img src="../images/map.png" alt="Map"/></p>', {"OEBPS/images/map.png": _photo()})
    placeholder = Converter().convert_bytes(data, "b.epub", ConvertOptions(images="placeholder"))
    assert "`[image: Map]`" in placeholder.markdown
    assert "](" not in placeholder.markdown
    omitted = Converter().convert_bytes(data, "b.epub", ConvertOptions(images="omit"))
    assert not omitted.document.assets
    assert "map.png" not in omitted.markdown
    assert "[image" not in omitted.markdown


def test_epub_svg_image_is_not_extracted():
    """An SVG can carry script; it is never written out as an asset."""
    data = _epub(
        '<p><img src="../images/map.svg" alt="Map"/></p>', {"OEBPS/images/map.svg": b"<svg>" + b" " * 4096}
    )
    r = Converter().convert_bytes(data, "b.epub")
    assert not r.document.assets
    assert "`[image: Map]`" in r.markdown


def test_epub_keeps_a_web_image_as_a_link():
    data = _epub('<p><img src="https://example.com/cover.png" alt="Cover"/></p>', {})
    assert "![Cover](https://example.com/cover.png)" in Converter().convert_bytes(data, "b.epub").markdown


def test_xml_document_converts_to_readable_text(convert, fixtures):
    r = convert(fixtures / "hard" / "catalog.xml")
    assert "Papyrus Field Guide" in r.markdown
    # Mixed content stays one sentence; the inline <em> isn't torn out.
    assert "How to read any document without an LLM." in r.markdown


def _templated_pdf(pages: int, header: str | None = None) -> bytes:
    """A PDF whose every page has the same shape: a 24 pt "Page N heading" and
    one body line that differs only in its page number, plus an optional 8 pt
    running header at the top margin. Built by hand, so no fixture blob."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(pages))
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>".encode())
    font = 3 + 2 * pages
    for i in range(pages):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font} 0 R >> >> /Contents {4 + 2 * i} 0 R >>".encode()
        )
        running = f"BT /F1 8 Tf 72 760 Td ({header}) Tj ET " if header else ""
        stream = (
            f"{running}BT /F1 24 Tf 72 700 Td (Page {i + 1} heading) Tj 0 -40 Td /F1 12 Tf "
            f"(This is body text on page {i + 1} of the QA test document.) Tj ET"
        ).encode()
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objects):
        offsets.append(len(out))
        out += f"{i + 1} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def test_templated_pages_keep_all_their_text(convert_bytes):
    """Lines that repeat on every page apart from the page number are not
    running headers when they are the page's heading and body."""
    r = convert_bytes(_templated_pdf(5), "template.pdf")
    for n in range(1, 6):
        assert f"Page {n} heading" in r.markdown
        assert f"This is body text on page {n} of the QA test document." in r.markdown
    assert "removed_running_text" not in r.document.metadata
    assert not any("scanned" in w for w in r.warnings)


def test_a_real_running_header_on_templated_pages_is_still_removed(convert_bytes):
    r = convert_bytes(_templated_pdf(5, header="Acme Corp Confidential"), "template.pdf")
    assert "Acme Corp Confidential" not in r.markdown
    assert r.document.metadata["removed_running_text"] == ["acme corp confidential"]
    assert "Page 3 heading" in r.markdown and "body text on page 3" in r.markdown


def test_long_financial_pdf_keeps_tables_and_drops_running_header(convert, fixtures):
    r = convert(fixtures / "hard" / "financial-12p.pdf")
    assert r.document.metadata["pages"] == 12
    assert r.markdown.count("| Region |") >= 10
    assert "removed_running_text" in r.document.metadata


def test_xml_mixed_content_keeps_words_apart(convert_bytes):
    xml = b"<root><e>Name:<first>Ada</first><last>Reed</last></e><e>x</e></root>"
    r = convert_bytes(xml, "p.xml")
    assert "Name: Ada Reed" in r.markdown


def test_the_scanned_pdf_warning_says_to_run_locally_with_ocr(convert):
    warning = next(w for w in convert(HARD / "scanned.pdf").warnings if "OCR" in w)
    assert "Run locally with OCR" in warning
    assert "`--ocr`" in warning and "`ocr=true`" in warning and "papyrus serve" in warning
    assert "hosted services do not run OCR" in warning


def test_ocr_that_cannot_run_warns_once_per_document(convert, monkeypatch):
    import builtins

    from papyrus.config import ConvertOptions
    from papyrus.parsers import ocr_notes

    real_import = builtins.__import__

    def no_pytesseract(name, *args, **kwargs):
        if name == "pytesseract":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_pytesseract)
    result = convert(HARD / "scanned.pdf", ConvertOptions(ocr=True))
    ocr_warnings = [w for w in result.warnings if "OCR" in w]
    assert ocr_warnings == [ocr_notes.UNAVAILABLE]
    assert "papyrus-engine[ocr]" in ocr_notes.UNAVAILABLE and "Tesseract" in ocr_notes.UNAVAILABLE


def test_a_missing_tesseract_program_warns_once_and_names_it(convert, monkeypatch):
    import sys
    import types

    from papyrus.config import ConvertOptions
    from papyrus.parsers import ocr_notes

    class TesseractNotFoundError(EnvironmentError):
        pass

    def image_to_string(_img):
        raise TesseractNotFoundError("tesseract is not installed or it's not in your PATH")

    fake = types.SimpleNamespace(image_to_string=image_to_string)
    monkeypatch.setitem(sys.modules, "pytesseract", fake)
    result = convert(HARD / "scanned.pdf", ConvertOptions(ocr=True))
    ocr_warnings = [w for w in result.warnings if "OCR" in w]
    assert ocr_warnings == [ocr_notes.UNAVAILABLE]


def test_no_ocr_hint_when_ocr_was_already_requested(convert):
    from papyrus.config import ConvertOptions

    result = convert(HARD / "scanned.pdf", ConvertOptions(ocr=True))
    assert not any("Run locally with OCR" in w for w in result.warnings)


def test_image_hint_only_without_ocr(convert):
    from papyrus.config import ConvertOptions

    image = HARD / "photo.png"
    plain = convert(image).warnings
    asked = convert(image, ConvertOptions(ocr=True)).warnings
    assert any("`ocr=true`" in w for w in plain)
    assert not any("Run locally with OCR" in w for w in asked)
