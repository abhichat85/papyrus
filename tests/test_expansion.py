"""Expansion and time guards for archives and the formats built on ZIP.

Each test names a way a small upload used to cost far more than its size:
a ZIP member that inflates past the per-file limit, nested archives that
each inflate a full ceiling of their own, a `.docx` whose `document.xml`
is a zip bomb, and Office or EPUB files too slow to finish inside the
time budget.
"""

from __future__ import annotations

import io
import zipfile

import pytest

from papyrus import ConvertOptions, Limits
from papyrus.errors import LimitExceededError
from papyrus.utils.zipguard import check_container_bytes

# A high ratio ceiling for the tests that are about something else: the
# members below are deliberately repetitive text.
LOOSE = {"max_archive_ratio": 10_000}


def _zip(members: dict[str, bytes | str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _docx(paragraphs: int, text: str = "a") -> bytes:
    """A real .docx whose body is `paragraphs` unstyled paragraphs."""
    import docx

    buffer = io.BytesIO()
    docx.Document().save(buffer)
    source = zipfile.ZipFile(io.BytesIO(buffer.getvalue()))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in source.infolist():
            data = source.read(item)
            if item.filename == "word/document.xml":
                body = f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" * paragraphs
                data = data.decode().replace("<w:body>", "<w:body>" + body, 1).encode()
            archive.writestr(item, data)
    return out.getvalue()


# ── archives ─────────────────────────────────────────────────────────


def test_a_member_past_the_per_file_limit_is_skipped_not_inflated(convert_bytes):
    """A member is a file and gets an upload's ceiling. Before this, a 3.4 MB
    archive inflated a 190 MB member and peaked at 2.5 GB converting it."""
    data = _zip({"small.txt": "kept", "huge.txt": "x" * 200_000})
    options = ConvertOptions(limits=Limits(max_file_bytes=50_000, **LOOSE))
    result = convert_bytes(data, "mixed.zip", options)
    assert "kept" in result.markdown
    assert "xxxx" not in result.markdown
    assert "Skipped: expands to" in result.markdown
    assert any("'huge.txt'" in w and "per-file limit" in w for w in result.warnings)
    assert result.document.metadata["converted"] == 1


def test_nested_archives_share_one_expansion_ceiling(convert_bytes):
    """Each inner archive passes its own up-front check; together they must
    not inflate more than one ceiling's worth."""
    inner = {f"inner{i}.zip": _zip({f"part{i}.txt": f"inner number {i} " * 2500}) for i in range(3)}
    data = _zip(inner)  # three 40 KB members, 120 KB in all
    options = ConvertOptions(limits=Limits(max_archive_bytes=100_000, **LOOSE))
    result = convert_bytes(data, "outer.zip", options)
    assert "inner number 0" in result.markdown
    assert "inner number 1" in result.markdown
    assert "inner number 2" not in result.markdown
    assert any("expansion ceiling" in w for w in result.warnings)


def test_the_expansion_tally_starts_fresh_for_each_conversion(convert_bytes):
    data = _zip({"a.txt": "a " * 20_000, "b.txt": "b " * 20_000})  # 80 KB in all
    options = ConvertOptions(limits=Limits(max_archive_bytes=100_000, **LOOSE))
    first = convert_bytes(data, "pair.zip", options)
    second = convert_bytes(data, "pair.zip", options)
    assert first.markdown == second.markdown
    assert not any("expansion ceiling" in w for w in second.warnings)


# ── formats that are ZIP files underneath ────────────────────────────


def test_a_docx_zip_bomb_is_refused_before_it_is_read(convert_bytes):
    data = _docx(80_000)  # document.xml: ~2.7 MB that compresses ~300:1
    with pytest.raises(LimitExceededError, match="zip bomb"):
        convert_bytes(data, "bomb.docx")


@pytest.mark.parametrize(
    ("name", "label"),
    [
        ("sample.docx", "Word document"),
        ("sample.pptx", "Presentation"),
        ("sample.xlsx", "Workbook"),
        ("hard/book.epub", "EPUB"),
    ],
)
def test_containers_past_the_expansion_ceiling_are_refused(convert_bytes, fixtures, name, label):
    data = (fixtures / name).read_bytes()
    options = ConvertOptions(limits=Limits(max_archive_bytes=1_000))
    with pytest.raises(LimitExceededError, match=f"^{label} expands to"):
        convert_bytes(data, name.rsplit("/", 1)[-1], options)


def test_the_ratio_check_spares_small_parts_and_can_be_skipped():
    limits = Limits()
    small = _zip({"styles.xml": "<a/>" * 100_000})  # 400 KB at a huge ratio: under the floor
    check_container_bytes(small, limits, "Word document")
    big = _zip({"sheet1.xml": "<c/>" * 1_000_000})  # 4 MB at a huge ratio
    with pytest.raises(LimitExceededError, match="zip bomb"):
        check_container_bytes(big, limits, "Workbook")
    check_container_bytes(big, limits, "Workbook", check_ratio=False)


def test_media_is_left_to_the_size_check_not_the_ratio_check():
    """A mostly white scan compresses past 200:1 honestly; only the markup a
    reader parses is judged by its ratio."""
    scan = _zip({"word/media/image1.bmp": b"\xff" * 3_000_000, "word/document.xml": "<w:document/>"})
    check_container_bytes(scan, Limits(), "Word document")


def test_bytes_that_are_not_a_zip_pass_the_guard_to_the_reader():
    check_container_bytes(b"not a zip at all", Limits(), "Word document")


# ── DOCX speed ───────────────────────────────────────────────────────


def test_docx_style_names_match_python_docx(fixtures):
    """The once-per-document lookup must give every paragraph the same style
    name python-docx's own (per-paragraph, scanning) lookup gives."""
    import docx

    from papyrus.parsers.office import _DocxStyleNames, _iter_body

    paths = [fixtures / "sample.docx", *sorted((fixtures / "hard").glob("*.docx"))]
    for path in paths:
        source = docx.Document(str(path))
        names = _DocxStyleNames(source)
        for item in _iter_body(source):
            if hasattr(item, "style") and hasattr(item, "_p"):
                expected = (item.style.name if item.style else "") or ""
                assert names(item) == expected, path.name


def test_docx_parsing_does_not_use_the_per_paragraph_style_lookup(convert_bytes, monkeypatch):
    """`Paragraph.style` scans the style sheet for every unstyled paragraph:
    a 34 MB document.xml ran for minutes. The parser resolves styles once."""
    from docx.text.paragraph import Paragraph

    def refuse(_self):
        raise AssertionError("Paragraph.style is the slow lookup")

    monkeypatch.setattr(Paragraph, "style", property(refuse))
    result = convert_bytes(_docx(500, "plain words"), "many.docx")
    assert result.markdown.count("plain words") == 500


# ── time budget ──────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("name", "module", "said"),
    [
        ("sample.docx", "office", "paragraphs and tables"),
        ("sample.pptx", "office", "first 1 of 3 slides"),
        ("sample.xlsx", "office", "sheets"),
        ("hard/book.epub", "epub", "chapters"),
    ],
)
def test_office_and_epub_stop_when_the_time_budget_runs_out(
    convert_bytes, fixtures, monkeypatch, name, module, said
):
    monkeypatch.setattr(f"papyrus.parsers.{module}.expired", lambda: True)
    data = (fixtures / name).read_bytes()
    result = convert_bytes(data, name.rsplit("/", 1)[-1], ConvertOptions(limits=Limits(max_seconds=40)))
    assert result.markdown.strip()  # always at least one block, slide, sheet or chapter
    assert any(said in w and "40 s" in w for w in result.warnings)
    assert result.stopped_early is True
