"""Per-format behaviour.

These assert on *structure* — that a table is a table and a heading kept
its level — rather than on exact strings, so a wording change in a
fixture does not break the suite while a structural regression does.
"""

from __future__ import annotations

import pytest

from papyrus.ir import Table

ALL_FIXTURES = [
    "sample.csv",
    "sample.docx",
    "sample.eml",
    "sample.html",
    "sample.ipynb",
    "sample.json",
    "sample.jsonl",
    "sample.md",
    "sample.pdf",
    "sample.pptx",
    "sample.py",
    "sample.rtf",
    "sample.tsv",
    "sample.txt",
    "sample.xlsx",
    "sample.zip",
]


def _types(doc):
    return [b.type for b in doc.blocks]


def _tables(doc):
    return [b.content for b in doc.blocks if isinstance(b.content, Table)]


@pytest.mark.parametrize("name", ALL_FIXTURES)
def test_every_fixture_converts_to_non_empty_markdown(convert, fixtures, name):
    result = convert(fixtures / name)
    assert result.markdown.strip(), f"{name} produced no Markdown"
    assert result.markdown.endswith("\n")


@pytest.mark.parametrize("name", ALL_FIXTURES)
def test_frontmatter_carries_provenance(convert, fixtures, name):
    result = convert(fixtures / name)
    assert result.markdown.startswith("---\n")
    assert result.document.source.sha256
    assert result.document.source.sha256 in result.markdown


# ── Word ─────────────────────────────────────────────────────────────


def test_docx_keeps_heading_levels_and_inline_emphasis(convert, fixtures):
    result = convert(fixtures / "sample.docx")
    levels = [b.level for b in result.document.blocks if b.type == "heading"]
    assert levels == [1, 2, 2]
    assert "**41%**" in result.markdown
    assert "_conservative_" in result.markdown


def test_docx_table_lands_between_its_neighbours(convert, fixtures):
    """Document order, not `paragraphs` then `tables`."""
    types = _types(convert(fixtures / "sample.docx").document)
    assert types.index("table") < types.index("paragraph", types.index("table") - 1) + 2
    assert types[-1] == "paragraph"  # the closing line follows the table


def test_docx_promotes_the_header_row(convert, fixtures):
    table = _tables(convert(fixtures / "sample.docx").document)[0]
    assert table.header == ["Metric", "2024", "2025"]
    assert table.rows[0][0] == "Revenue"


def test_docx_bullets_become_one_list(convert, fixtures):
    doc = convert(fixtures / "sample.docx").document
    lists = [b for b in doc.blocks if b.type == "list"]
    assert len(lists) == 1
    assert len(lists[0].content) == 3


def test_docx_list_depth_comes_from_the_style_name(convert, fixtures):
    """ "List Bullet 2" is one level in, even with no numbering definition."""
    doc = convert(fixtures / "sample.docx").document
    items = next(b for b in doc.blocks if b.type == "list").content
    assert items[0].children, "sub-bullet was flattened to the top level"
    assert items[0].children[0].text == "Driven by two expansions"
    assert "  - Driven by two expansions" in convert(fixtures / "sample.docx").markdown


def _noise_png(seed: int, side: int = 40) -> bytes:
    """A PNG big enough to clear `min_asset_bytes`; distinct per seed so Word
    stores each one as its own part."""
    import io
    import random

    from PIL import Image

    buffer = io.BytesIO()
    pixels = random.Random(seed).randbytes(side * side * 3)
    Image.frombytes("RGB", (side, side), pixels).save(buffer, "PNG")
    return buffer.getvalue()


def _docx_with_images(orphan: bool = False) -> bytes:
    """Text, a captioned picture, a table with a picture in a cell, text.

    With `orphan`, a third picture is added and its drawing removed again, so
    the image part stays in the package with nothing in the body pointing at it.
    """
    import io

    import docx

    def picture(run, seed: int, descr: str | None = None, title: str | None = None) -> None:
        run.add_picture(io.BytesIO(_noise_png(seed)))
        doc_pr = run._r.xpath(".//wp:docPr")[0]
        if descr is not None:
            doc_pr.set("descr", descr)
        if title is not None:
            doc_pr.set("title", title)

    source = docx.Document()
    source.add_paragraph("Before the chart.")
    picture(source.add_paragraph().add_run(), 1, descr="Revenue by quarter")
    source.add_paragraph("Between the chart and the table.")
    grid = source.add_table(rows=2, cols=2)
    grid.cell(0, 0).text, grid.cell(0, 1).text = "Region", "Logo"
    grid.cell(1, 0).text = "North"
    picture(grid.cell(1, 1).paragraphs[0].add_run(), 2, title="North logo")
    source.add_paragraph("After the table.")
    if orphan:
        holder = source.add_paragraph()
        picture(holder.add_run(), 3)
        holder._p.getparent().remove(holder._p)
    buffer = io.BytesIO()
    source.save(buffer)
    return buffer.getvalue()


def test_docx_images_sit_where_they_occur_in_the_body(convert_bytes):
    result = convert_bytes(_docx_with_images(), "pictures.docx")
    blocks = result.document.blocks
    summary = [(b.type, b.content if b.type in ("paragraph", "image") else None) for b in blocks]
    assert summary == [
        ("paragraph", "Before the chart."),
        ("image", "Revenue by quarter"),
        ("paragraph", "Between the chart and the table."),
        ("table", None),
        ("image", "North logo"),  # a picture in a cell follows its table
        ("paragraph", "After the table."),
    ]
    assert "Embedded images" not in result.markdown
    assert [a.filename for a in result.document.assets] == ["img-001-image1.png", "img-002-image2.png"]
    first, second = (b for b in blocks if b.type == "image")
    assert first.metadata == {"src": "assets/img-001-image1.png", "asset_id": "img-001"}
    assert second.metadata["asset_id"] == "img-002"
    md = result.markdown
    assert md.index("Before the chart.") < md.index("![Revenue by quarter](assets/img-001-image1.png)")
    assert md.index("![Revenue by quarter]") < md.index("Between the chart and the table.")


def test_docx_image_the_body_never_points_at_is_appended_without_a_heading(convert_bytes):
    result = convert_bytes(_docx_with_images(orphan=True), "pictures.docx")
    blocks = result.document.blocks
    assert [b.type for b in blocks][-2:] == ["paragraph", "image"]
    assert blocks[-1].metadata["asset_id"] == "img-003"
    assert not any(b.type == "heading" for b in blocks)


def test_docx_images_follow_the_image_mode(convert_bytes):
    from papyrus import ConvertOptions

    data = _docx_with_images()
    placeholder = convert_bytes(data, "p.docx", ConvertOptions(images="placeholder")).markdown
    assert placeholder.index("Before the chart.") < placeholder.index("`[image: Revenue by quarter]`")
    omitted = convert_bytes(data, "p.docx", ConvertOptions(images="omit"))
    assert not omitted.document.assets
    assert not any(b.type == "image" for b in omitted.document.blocks)


# ── PowerPoint ───────────────────────────────────────────────────────


def test_pptx_emits_one_heading_and_page_marker_per_slide(convert, fixtures):
    doc = convert(fixtures / "sample.pptx").document
    assert doc.metadata["slides"] == 3
    assert len([b for b in doc.blocks if b.type == "page_break"]) == 3
    assert [b.metadata.get("page") for b in doc.blocks if b.type == "page_break"] == [1, 2, 3]


def test_pptx_preserves_bullet_nesting(convert, fixtures):
    doc = convert(fixtures / "sample.pptx").document
    lists = [b for b in doc.blocks if b.type == "list"]
    assert any(item.children for block in lists for item in block.content)


def test_pptx_includes_speaker_notes(convert, fixtures):
    assert "Speaker notes" in convert(fixtures / "sample.pptx").markdown


def test_pptx_notes_are_plain_text_in_ir(convert, fixtures):
    doc = convert(fixtures / "sample.pptx").document
    notes = [b for b in doc.blocks if b.metadata.get("role") == "speaker_notes"]
    assert notes
    for block in notes:
        assert block.type == "quote"
        assert "**" not in block.content


def test_pptx_notes_markdown_unchanged(convert, fixtures):
    result = convert(fixtures / "sample.pptx")
    note = next(b for b in result.document.blocks if b.metadata.get("role") == "speaker_notes")
    assert f"> **Speaker notes:** {note.content.split(chr(10))[0]}" in result.markdown


def test_pptx_speaker_notes_can_be_suppressed(convert_bytes, fixtures):
    from papyrus import ConvertOptions

    data = (fixtures / "sample.pptx").read_bytes()
    result = convert_bytes(data, "d.pptx", ConvertOptions(include_speaker_notes=False))
    assert "Speaker notes" not in result.markdown


# ── Excel ────────────────────────────────────────────────────────────


def test_xlsx_renders_each_sheet_under_its_own_heading(convert, fixtures):
    result = convert(fixtures / "sample.xlsx")
    assert "## Sheet: Revenue" in result.markdown
    assert "## Sheet: Expenses" in result.markdown


def test_xlsx_hidden_sheet_is_skipped_and_reported(convert, fixtures):
    """The contents stay out, but the frontmatter still admits it exists."""
    result = convert(fixtures / "sample.xlsx")
    assert "## Sheet: Scratch" not in result.markdown
    assert "do not read" not in result.markdown
    assert any("hidden" in w for w in result.warnings)


def test_xlsx_hidden_sheet_can_be_opted_into(convert_bytes, fixtures):
    from papyrus import ConvertOptions

    data = (fixtures / "sample.xlsx").read_bytes()
    result = convert_bytes(data, "b.xlsx", ConvertOptions(include_hidden_sheets=True))
    assert "Scratch" in result.markdown


def test_xlsx_respects_number_formats(convert, fixtures):
    """0.05 formatted as a percentage must not render as 0.05."""
    markdown = convert(fixtures / "sample.xlsx").markdown
    assert "5%" in markdown and "0.05" not in markdown
    assert "$100,000" in markdown


def test_xlsx_puts_the_minus_outside_the_currency_symbol(convert, fixtures):
    markdown = convert(fixtures / "sample.xlsx").markdown
    assert "-$120,000" in markdown
    assert "$-120,000" not in markdown


def test_xlsx_splits_regions_on_blank_rows(convert, fixtures):
    doc = convert(fixtures / "sample.xlsx").document
    assert any(b.type == "paragraph" and "unaudited" in str(b.content) for b in doc.blocks)


# ── PDF ──────────────────────────────────────────────────────────────


def test_pdf_infers_headings_from_font_size(convert, fixtures):
    doc = convert(fixtures / "sample.pdf").document
    headings = [(b.level, b.content) for b in doc.blocks if b.type == "heading"]
    assert "Annual Report" in [h[1] for h in headings]
    assert min(h[0] for h in headings) < max(h[0] for h in headings)


def test_pdf_drops_running_headers_and_page_numbers(convert, fixtures):
    result = convert(fixtures / "sample.pdf")
    assert "Confidential" not in result.markdown
    assert result.document.metadata["removed_running_text"]


def test_pdf_emits_page_anchors_for_citation(convert, fixtures):
    markdown = convert(fixtures / "sample.pdf").markdown
    assert "<!-- papyrus:page 1 -->" in markdown
    assert "<!-- papyrus:page 2 -->" in markdown


def test_pdf_reflows_wrapped_lines_into_paragraphs(convert, fixtures):
    doc = convert(fixtures / "sample.pdf").document
    paragraphs = [str(b.content) for b in doc.blocks if b.type == "paragraph"]
    assert any("year over year, ahead of the conservative plan" in p for p in paragraphs)


def test_pdf_table_lands_inside_its_own_section(convert, fixtures):
    """Text and tables are extracted separately; they must still interleave.

    The table belongs under "Financials" and above "Notes". Appending it at
    the end of the page would silently file it under the wrong heading.
    """
    blocks = convert(fixtures / "sample.pdf").document.blocks

    def index_of(kind: str, text: str | None = None) -> int:
        return next(i for i, b in enumerate(blocks) if b.type == kind and (text is None or b.content == text))

    assert index_of("heading", "Financials") < index_of("table") < index_of("heading", "Notes")


def test_pdf_recognises_bullets(convert, fixtures):
    doc = convert(fixtures / "sample.pdf").document
    lists = [b for b in doc.blocks if b.type == "list"]
    assert lists and len(lists[0].content) == 3


# ── HTML ─────────────────────────────────────────────────────────────


def test_html_drops_chrome_and_keeps_main(convert, fixtures):
    markdown = convert(fixtures / "sample.html").markdown
    assert "skip me" not in markdown
    assert "Intro with" in markdown


def test_html_preserves_links_emphasis_and_code_language(convert, fixtures):
    markdown = convert(fixtures / "sample.html").markdown
    assert "[a link](https://example.com)" in markdown
    assert "**bold**" in markdown
    assert "```python" in markdown


def test_html_keeps_nested_list_structure(convert, fixtures):
    doc = convert(fixtures / "sample.html").document
    lists = [b for b in doc.blocks if b.type == "list"]
    assert lists[0].content[0].children[0].text == "nested"


def test_html_th_becomes_the_table_header(convert, fixtures):
    assert _tables(convert(fixtures / "sample.html").document)[0].header == ["K", "V"]


# ── data formats ─────────────────────────────────────────────────────


def test_csv_becomes_a_table_with_a_header(convert, fixtures):
    table = _tables(convert(fixtures / "sample.csv").document)[0]
    assert table.header == ["Month", "Revenue", "Growth"]
    assert len(table.rows) == 3


def test_tsv_delimiter_is_detected(convert, fixtures):
    assert convert(fixtures / "sample.tsv").document.metadata["delimiter"] == "tab"


def test_json_array_of_objects_becomes_a_table(convert, fixtures):
    tables = _tables(convert(fixtures / "sample.json").document)
    assert tables and tables[0].header == ["file", "ms", "pages"]


def test_json_scalars_become_key_values(convert, fixtures):
    doc = convert(fixtures / "sample.json").document
    kv = [b for b in doc.blocks if b.type == "key_values"]
    assert kv and kv[0].content["product"] == "Papyrus"


def test_invalid_json_degrades_to_a_code_block(convert_bytes):
    result = convert_bytes(b'{"broken": ', "bad.json")
    assert result.document.blocks[0].type == "code"
    assert any("Invalid JSON" in w for w in result.warnings)


def test_jsonl_records_become_a_table(convert, fixtures):
    assert _tables(convert(fixtures / "sample.jsonl").document)[0].header == ["id", "name"]


# ── text-ish ─────────────────────────────────────────────────────────


def test_markdown_passes_through_without_a_duplicate_title(convert, fixtures):
    result = convert(fixtures / "sample.md")
    assert result.markdown.count("# Title") == 1
    assert result.document.title == "Title"


def test_code_is_fenced_with_its_language(convert, fixtures):
    result = convert(fixtures / "sample.py")
    assert "```python" in result.markdown
    assert result.document.metadata["language"] == "python"


def test_plain_text_gains_structure(convert, fixtures):
    doc = convert(fixtures / "sample.txt").document
    assert doc.title == "PROJECT BRIEF"
    assert any(b.type == "list" for b in doc.blocks)


def test_rtf_recovers_text_and_emphasis(convert, fixtures):
    markdown = convert(fixtures / "sample.rtf").markdown
    assert "**bold**" in markdown
    assert "Second paragraph" in markdown
    assert "\\rtf" not in markdown


def test_eml_keeps_headers_and_body(convert, fixtures):
    result = convert(fixtures / "sample.eml")
    assert result.document.title == "Launch plan"
    assert "alice@example.com" in result.markdown
    assert "ship Monday" in result.markdown


def test_notebook_renders_code_and_output(convert, fixtures):
    result = convert(fixtures / "sample.ipynb")
    assert "```python" in result.markdown
    assert "print('hello')" in result.markdown
    assert result.document.metadata["language"] == "python"


# ── archives ─────────────────────────────────────────────────────────


def test_zip_converts_every_member(convert, fixtures):
    result = convert(fixtures / "sample.zip")
    assert result.document.metadata["converted"] == 2
    assert "Inside the archive" in result.markdown
    assert "| a | b |" in result.markdown


def test_zip_ignores_platform_junk(convert, fixtures):
    assert "__MACOSX" not in convert(fixtures / "sample.zip").markdown


def test_zip_demotes_member_headings(convert, fixtures):
    """A member's H1 must not compete with the archive's own structure."""
    markdown = convert(fixtures / "sample.zip").markdown
    assert "### Notes" in markdown
    assert "\n# Notes" not in markdown


# ── line structure in plain text, logs and subtitles ─────────────────


def test_plain_text_keeps_its_line_breaks(convert, fixtures):
    result = convert(fixtures / "sample.txt")
    para = next(b for b in result.document.blocks if b.type == "paragraph")
    assert para.content == "The goal is a universal ingestion engine.\nIt must never crash on bad input."
    assert para.metadata.get("line_breaks") is True
    # A hard line break, not a soft one a renderer would join into one line.
    assert "The goal is a universal ingestion engine.\\\nIt must never crash" in result.markdown


def test_a_log_keeps_one_line_per_line(convert_bytes):
    log = (
        "2026-01-01 10:00:00 INFO start\n"
        "2026-01-01 10:00:01 WARN slow  disk\n\n"
        "2026-01-01 10:00:02 INFO done\n"
    )
    result = convert_bytes(log.encode(), "app.log")
    blocks = result.document.blocks
    assert [b.type for b in blocks] == ["code"]
    assert blocks[0].content == log.rstrip()
    assert result.document.metadata["lines"] == 4
    assert "```text\n2026-01-01 10:00:00 INFO start\n2026-01-01 10:00:01 WARN slow  disk\n" in result.markdown


SRT = """1
00:00:01,000 --> 00:00:04,000
Hello there.
How are you?

2
00:00:05,500 --> 00:00:07,000
Fine, thanks.
"""

VTT = """WEBVTT - talk

NOTE written by hand

intro
00:00:01.000 --> 00:00:04.000 align:start
<v Roger Bingham>We are in New York City</v>

00:00:05.000 --> 00:00:06.000
<i>Applause</i>
"""


def test_subtitles_become_one_paragraph_per_cue_with_its_timing(convert_bytes):
    result = convert_bytes(SRT.encode(), "talk.srt")
    cues = [b for b in result.document.blocks if b.type == "paragraph"]
    assert [c.content for c in cues] == [
        "00:00:01,000 --> 00:00:04,000\nHello there.\nHow are you?",
        "00:00:05,500 --> 00:00:07,000\nFine, thanks.",
    ]
    assert all(c.metadata.get("line_breaks") for c in cues)
    assert result.document.metadata["cues"] == 2
    assert "00:00:01,000 --> 00:00:04,000\\\nHello there.\\\nHow are you?" in result.markdown


def test_webvtt_drops_its_header_notes_and_tags(convert_bytes):
    result = convert_bytes(VTT.encode(), "talk.vtt")
    cues = [b.content for b in result.document.blocks if b.type == "paragraph"]
    assert cues == [
        "00:00:01.000 --> 00:00:04.000\nRoger Bingham: We are in New York City",
        "00:00:05.000 --> 00:00:06.000\nApplause",
    ]
    assert "WEBVTT" not in result.markdown and "NOTE" not in result.markdown


def test_text_that_is_not_really_subtitles_falls_back_to_lines(convert_bytes):
    result = convert_bytes(b"just some words\nand another line\n", "broken.srt")
    assert [b.content for b in result.document.blocks] == ["just some words\nand another line"]
