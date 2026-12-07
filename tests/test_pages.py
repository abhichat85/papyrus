"""Page counting: the cheap pre-count, archive totals, and billable pages."""

from __future__ import annotations

import io
import zipfile

from papyrus import Converter
from papyrus.config import ConvertOptions, Limits
from papyrus.pages import billable_pages, count_pages, estimate_pages


def _zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _encrypted_pdf() -> bytes:
    import pymupdf

    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "secret")
    data = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
    doc.close()
    return data


def test_count_pages_pdf_pptx_zip_and_none(fixtures):
    assert count_pages((fixtures / "hard" / "financial-12p.pdf").read_bytes(), "a.pdf") == 12
    assert (
        count_pages((fixtures / "sample.pptx").read_bytes(), "d.pptx")
        == Converter().convert(fixtures / "sample.pptx").document.metadata["slides"]
    )
    assert count_pages(b"%PDF-1.7 garbage", "bad.pdf") is None
    assert count_pages((fixtures / "sample.docx").read_bytes(), "x.docx") is None


def test_count_pages_never_raises_on_hostile_input(fixtures):
    assert count_pages(_encrypted_pdf(), "locked.pdf") is None
    assert count_pages(b"", "empty.pdf") is None
    assert count_pages(b"PK\x03\x04 not really a zip", "x.zip") is None
    assert count_pages(bytes(range(256)) * 4, "noise.bin") is None
    pdf = (fixtures / "sample.pdf").read_bytes()
    assert count_pages(pdf[: len(pdf) // 3], "truncated.pdf") in (None, 1, 2, 3)


def test_a_zip_without_paged_members_has_no_page_count(fixtures):
    assert count_pages(_zip({"a.txt": b"hello", "b.md": b"# hi"}), "t.zip") is None


def test_nested_zip_sums_pages_through_levels(fixtures):
    inner = _zip({"a.pdf": (fixtures / "sample.pdf").read_bytes()})
    outer = _zip({"inner.zip": inner, "b.pdf": (fixtures / "sample.pdf").read_bytes()})
    n = count_pages((fixtures / "sample.pdf").read_bytes(), "s.pdf")
    assert count_pages(outer, "o.zip") == 2 * n
    assert Converter().convert_bytes(outer, "o.zip").document.metadata["pages"] == 2 * n


def test_zip_counts_slides_and_pages_together(fixtures):
    deck = (fixtures / "sample.pptx").read_bytes()
    pdf = (fixtures / "sample.pdf").read_bytes()
    slides = count_pages(deck, "d.pptx")
    pages = count_pages(pdf, "p.pdf")
    archive = _zip({"d.pptx": deck, "p.pdf": pdf, "notes.txt": b"just words"})
    assert count_pages(archive, "a.zip") == slides + pages

    meta = Converter().convert_bytes(archive, "a.zip").document.metadata
    assert meta["pages"] == pages and meta["slides"] == slides
    by_name = {m["name"]: m for m in meta["member_counts"]}
    assert by_name["d.pptx"]["slides"] == slides and by_name["d.pptx"]["pages"] is None
    assert by_name["p.pdf"]["pages"] == pages
    assert by_name["notes.txt"] == {"name": "notes.txt", "pages": None, "slides": None, "words": 2}


def test_archive_keeps_its_member_count(fixtures):
    """`members` was the member count before 1.0; it stays an int."""
    meta = Converter().convert(fixtures / "hard" / "mixed.zip").document.metadata
    assert isinstance(meta["members"], int)


def test_nested_members_are_listed_by_path(fixtures):
    inner = _zip({"a.pdf": (fixtures / "sample.pdf").read_bytes()})
    outer = _zip({"inner.zip": inner})
    meta = Converter().convert_bytes(outer, "o.zip").document.metadata
    assert [m["name"] for m in meta["member_counts"]] == ["inner.zip/a.pdf"]


def test_member_counts_stay_out_of_the_frontmatter(fixtures):
    result = Converter().convert(fixtures / "hard" / "mixed.zip")
    assert "member_counts" not in result.markdown


def test_archive_nesting_limit_is_enforced():
    data = _zip({"note.md": b"# deepest"})
    for level in range(6):
        data = _zip({f"level{level}.zip": data})
    result = Converter().convert_bytes(data, "deep.zip")
    assert "deepest" not in result.markdown
    assert any("nesting" in w for w in result.warnings)


def test_billable_pages_rules(fixtures):
    pdf = Converter().convert(fixtures / "hard" / "financial-12p.pdf")
    assert billable_pages(pdf) == 12
    txt = Converter().convert_bytes(("word " * 1001).encode(), "t.txt")
    assert billable_pages(txt) == 3


def test_billable_pages_for_decks_short_text_and_archives(fixtures):
    deck = Converter().convert(fixtures / "sample.pptx")
    assert billable_pages(deck) == deck.document.metadata["slides"]
    assert billable_pages(Converter().convert_bytes(b"hi", "t.txt")) == 1

    pdf = (fixtures / "sample.pdf").read_bytes()
    n = count_pages(pdf, "p.pdf")
    archive = _zip({"p.pdf": pdf, "long.txt": ("word " * 501).encode(), "short.txt": b"hi"})
    # Each member counted by its own rule: n pages + 2 + 1.
    assert billable_pages(Converter().convert_bytes(archive, "a.zip")) == n + 3


def test_count_pages_skips_the_members_the_archive_parser_skips(fixtures):
    pdf = (fixtures / "sample.pdf").read_bytes()
    n = count_pages(pdf, "s.pdf")
    archive = _zip({"__MACOSX/x.pdf": pdf, "node_modules/y.pdf": pdf, "a.pdf": pdf})
    assert count_pages(archive, "o.zip") == n
    assert Converter().convert_bytes(archive, "o.zip").document.metadata["pages"] == n


def test_archive_without_paged_members_reports_no_pages_or_slides_anywhere():
    result = Converter().convert_bytes(_zip({"a.txt": b"hello", "b.md": b"# hi"}), "t.zip")
    summary = result.summary()
    assert summary["pages"] is None and summary["slides"] is None
    assert "pages:" not in result.markdown and "slides:" not in result.markdown
    assert count_pages(_zip({"a.txt": b"hello"}), "t.zip") is None


def _pdf(pages: int) -> bytes:
    import pymupdf

    doc = pymupdf.open()
    for n in range(pages):
        doc.new_page().insert_text((72, 72), f"Page {n + 1}")
    data = doc.tobytes()
    doc.close()
    return data


def test_count_pages_counts_a_zipped_pdf_with_leading_junk_as_conversion_does():
    # Named .pdf, junk before %PDF: detection goes by the name and PyMuPDF
    # skips the junk, so the archive converts it. The count has to see it too.
    junk = b"leading junk before the header\n" + _pdf(3)
    archive = _zip({"junk.pdf": junk, "clean.pdf": _pdf(2)})
    converted = Converter().convert_bytes(archive, "a.zip").document.metadata["pages"]
    assert converted == 5
    assert count_pages(archive, "a.zip") == converted


def test_count_pages_agrees_with_conversion_on_a_top_level_pdf_with_leading_junk():
    junk = b"leading junk before the header\n" + _pdf(3)
    assert count_pages(junk, "a.pdf") == Converter().convert_bytes(junk, "a.pdf").document.metadata["pages"]
    # Without a .pdf name it is not detected as a PDF, by either.
    assert count_pages(junk, "upload") is None
    assert Converter().convert_bytes(junk, "upload").document.metadata.get("pages") is None


def test_billable_pages_counts_only_the_pages_a_limit_let_through():
    # What a conversion bills is what it converted, not the file's total.
    options = ConvertOptions(limits=Limits(max_pdf_pages=2))
    pdf = _pdf(5)
    assert count_pages(pdf, "p.pdf") == 5
    result = Converter().convert_bytes(pdf, "p.pdf", options)
    assert result.truncated is True
    assert billable_pages(result) == 2
    archive = Converter().convert_bytes(_zip({"a.pdf": pdf, "b.pdf": _pdf(1)}), "a.zip", options)
    assert billable_pages(archive) == 2 + 1


def test_billable_pages_counts_only_the_pages_read_before_the_time_budget(monkeypatch):
    calls = iter([False, False, True])  # pages 2 and 3 read, then out of time
    monkeypatch.setattr("papyrus.parsers.pdf.expired", lambda: next(calls, True))
    options = ConvertOptions(limits=Limits(max_seconds=40))
    result = Converter().convert_bytes(_pdf(6), "p.pdf", options)
    assert result.stopped_early is True
    assert billable_pages(result) == 3


def test_estimate_pages_caps_each_document_at_the_page_and_slide_limits(fixtures):
    limits = Limits(max_pdf_pages=2, max_slides=1)
    options = ConvertOptions(limits=limits)
    deck = (fixtures / "sample.pptx").read_bytes()
    for data, name in (
        (_pdf(5), "p.pdf"),
        (deck, "d.pptx"),
        (_zip({"a.pdf": _pdf(5), "b.pdf": _pdf(1), "d.pptx": deck}), "a.zip"),
    ):
        expected = billable_pages(Converter().convert_bytes(data, name, options))
        assert estimate_pages(data, name, limits) == expected, name
    assert estimate_pages(_pdf(5), "p.pdf", Limits()) == count_pages(_pdf(5), "p.pdf") == 5
    assert estimate_pages(b"%PDF-1.7 garbage", "bad.pdf", limits) is None
    assert estimate_pages(b"hello", "t.txt", limits) is None


def test_count_pages_skips_a_member_over_the_file_limit_as_conversion_does():
    # A member is a file: the archive parser skips one past the per-file
    # limit unconverted, so the count leaves it out too.
    limits = Limits(max_file_bytes=1200)
    member = _pdf(3)
    assert len(member) > limits.max_file_bytes
    archive = _zip({"big.pdf": member, "small.pdf": _pdf(1)})
    assert len(archive) <= limits.max_file_bytes
    result = Converter().convert_bytes(archive, "a.zip", ConvertOptions(limits=limits))
    assert any("'big.pdf'" in w and "per-file limit" in w for w in result.warnings)
    assert billable_pages(result) == 1
    assert estimate_pages(archive, "a.zip", limits) == 1
