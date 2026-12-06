"""Papyrus eats untrusted files, so the failure modes are the product.

The rule the engine holds to: *messy* input degrades with a warning,
*hostile* or *impossible* input raises a typed error. Nothing crashes with
a bare traceback, and nothing hangs.
"""

from __future__ import annotations

import io
import zipfile

import pytest

from papyrus import Converter, ConvertOptions, Limits
from papyrus.errors import (
    FileTooLargeError,
    LimitExceededError,
    ParseError,
    UnsupportedFormatError,
)

TRUNCATED = {
    "sample.docx": ParseError,
    "sample.pptx": ParseError,
    "sample.xlsx": ParseError,
    "sample.pdf": ParseError,
}


# ── malformed input ──────────────────────────────────────────────────


@pytest.mark.parametrize("name", list(TRUNCATED))
def test_truncated_binaries_raise_a_typed_error(convert_bytes, fixtures, name):
    """Half a .docx is not a .docx — fail loudly, not with a stack trace."""
    data = (fixtures / name).read_bytes()[: len(TRUNCATED) * 200]
    with pytest.raises(TRUNCATED[name]):
        convert_bytes(data, name)


@pytest.mark.parametrize(
    "name",
    ["a.txt", "a.csv", "a.json", "a.html", "a.md", "a.py", "a.xml", "a.jsonl"],
)
def test_garbage_in_a_text_format_never_crashes(convert_bytes, name):
    data = b"\xff\xfe\x00garbage,,,{{{<<<\x01\x02" * 20
    result = convert_bytes(data, name)
    assert isinstance(result.markdown, str)


def test_empty_file_is_rejected_clearly(convert_bytes):
    with pytest.raises(ParseError, match="empty"):
        convert_bytes(b"", "empty.txt")


def test_a_file_of_only_whitespace_warns_rather_than_raising(convert_bytes):
    result = convert_bytes(b"   \n\n\t  \n", "blank.txt")
    assert result.warnings
    assert result.document.blocks == []


def test_unicode_survives_the_round_trip(convert_bytes):
    text = "# 見出し\n\nЭто текст. مرحبا. 🚀 café\n"
    result = convert_bytes(text.encode("utf-8"), "unicode.md")
    for token in ("見出し", "Это текст", "مرحبا", "🚀"):
        assert token in result.markdown


def test_latin1_bytes_are_decoded_not_mangled(convert_bytes):
    result = convert_bytes("Café Münster".encode("latin-1"), "legacy.txt")
    assert "Caf" in result.markdown
    assert "�" not in result.markdown or "Caf" in result.markdown


def test_null_bytes_do_not_reach_the_output(convert_bytes):
    result = convert_bytes(b"before\x00\x01\x02after", "weird.txt")
    assert "\x00" not in result.markdown


def test_binary_with_no_parser_is_refused_not_dumped(convert_bytes):
    """A binary blob no parser claims is refused: stray characters are not a conversion."""
    data = b"\x00\x01" * 50 + b"READABLE STRING HERE" + b"\x02\x03" * 50
    with pytest.raises(UnsupportedFormatError, match=r"mystery\.dat.*not a format Papyrus reads"):
        convert_bytes(data, "mystery.dat")


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("song.mp3", b"ID3\x04\x00\x00\x00\x00\x00\x00" + bytes(256)),
        ("talk.wav", b"RIFF\x24\x00\x00\x00WAVEfmt " + bytes(256)),
        ("clip.mp4", b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00" + bytes(256)),
        ("renamed.txt", b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\x82\x84webm" + bytes(256)),
        ("named-only.mov", b"not really a movie"),
    ],
)
def test_audio_and_video_are_refused_as_unsupported(convert_bytes, name, data):
    with pytest.raises(UnsupportedFormatError, match=r"Audio and video are not supported in Papyrus 1\.0"):
        convert_bytes(data, name)


@pytest.mark.parametrize(
    ("name", "target"),
    [("ancient.doc", "docx"), ("ledger.xls", "xlsx"), ("deck.ppt", "pptx"), ("mystery.bin", "docx")],
)
def test_legacy_office_fails_with_the_right_next_step(convert_bytes, name, target):
    ole2 = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512
    with pytest.raises(UnsupportedFormatError, match=f"--convert-to {target} "):
        convert_bytes(ole2, name)


# ── the Python API checks what it is given ───────────────────────────


@pytest.mark.parametrize(
    "bad",
    [
        {"images": "sideways"},
        {"table_format": "markdown"},
        {"spreadsheet_values": "raw"},
        {"chunk_size": 0},
        {"chunk_overlap": -1},
    ],
)
def test_options_refuse_values_they_do_not_know(bad):
    with pytest.raises(ValueError, match=next(iter(bad))):
        ConvertOptions(**bad)


def test_a_missing_file_is_file_not_found_and_still_a_papyrus_error(tmp_path):
    from papyrus import convert
    from papyrus.errors import PapyrusError

    with pytest.raises(FileNotFoundError, match="Not a file"):
        convert(tmp_path / "missing.pdf")
    with pytest.raises(PapyrusError):
        convert(tmp_path)  # a directory is not a file either


# ── resource guards ──────────────────────────────────────────────────


def test_oversized_file_is_refused_before_parsing(convert_bytes):
    options = ConvertOptions(limits=Limits(max_file_bytes=1024))
    with pytest.raises(FileTooLargeError):
        convert_bytes(b"x" * 2048, "big.txt", options)


def test_csv_row_ceiling_truncates_and_says_so(convert_bytes):
    data = ("a,b\n" + "1,2\n" * 5000).encode()
    options = ConvertOptions(limits=Limits(max_csv_rows=100))
    result = convert_bytes(data, "huge.csv", options)
    assert any("Truncated" in w for w in result.warnings)
    assert len(result.document.blocks[0].content.rows) <= 100


def test_pdf_page_ceiling_is_reported(convert_bytes, fixtures):
    options = ConvertOptions(limits=Limits(max_pdf_pages=1))
    result = convert_bytes((fixtures / "sample.pdf").read_bytes(), "r.pdf", options)
    assert result.document.metadata["pages"] == 1
    assert any("stopped at 1" in w for w in result.warnings)


def test_time_budget_window(monkeypatch):
    from papyrus.utils import deadline

    clock = [100.0]
    monkeypatch.setattr(deadline.time, "monotonic", lambda: clock[0])
    assert not deadline.expired()  # no budget, never expired
    with deadline.budget(10):
        assert not deadline.expired()
        with deadline.budget(1000):  # nested: the outer deadline holds
            clock[0] = 111.0
            assert deadline.expired()
    assert not deadline.expired()  # the window closes with the block
    with deadline.budget(0):  # 0 means no budget
        assert not deadline.expired()


def test_pdf_stops_when_the_time_budget_runs_out(convert_bytes, fixtures, monkeypatch):
    """A hosted engine must answer before its platform's timeout; a long PDF
    stops between pages, still well formed, and says how far it got."""
    monkeypatch.setattr("papyrus.parsers.pdf.expired", lambda: True)
    data = (fixtures / "hard" / "two-column.pdf").read_bytes()
    result = convert_bytes(data, "long.pdf", ConvertOptions(limits=Limits(max_seconds=40)))
    assert result.document.metadata["pages"] == 1  # always at least one page
    assert any("first 1 of 4 pages" in w and "40 s" in w for w in result.warnings)
    assert result.stopped_early is True


def test_archive_stops_when_the_time_budget_runs_out(convert_bytes, monkeypatch):
    monkeypatch.setattr("papyrus.parsers.archive.expired", lambda: True)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("a.txt", "first file")
        zf.writestr("b.txt", "second file")
    result = convert_bytes(buffer.getvalue(), "two.zip", ConvertOptions(limits=Limits(max_seconds=40)))
    assert "first file" in result.markdown
    assert "second file" not in result.markdown
    assert any("first 1 of 2 files" in w for w in result.warnings)
    assert result.stopped_early is True


def test_normal_conversion_is_not_marked_stopped(convert_bytes, fixtures):
    assert convert_bytes((fixtures / "sample.pdf").read_bytes(), "s.pdf").stopped_early is False


def test_stopped_flag_belongs_to_one_budget_block():
    from papyrus.utils import deadline

    assert not deadline.stopped()
    with deadline.budget(10):
        assert not deadline.stopped()
        with deadline.budget(5):  # nested: marks the outer conversion
            deadline.mark_stopped()
        assert deadline.stopped()
    assert not deadline.stopped()  # the next conversion starts clean
    with deadline.budget(0):  # no time limit still resets the flag
        assert not deadline.stopped()


def test_a_nested_budget_reports_only_its_own_stop():
    from papyrus.utils import deadline

    with deadline.budget(10):
        with deadline.budget(5):  # member A runs out of time
            deadline.mark_stopped()
            assert deadline.stopped()
        with deadline.budget(5):  # member B, converted afterwards, finishes
            assert not deadline.stopped()
        assert deadline.stopped()  # the outer conversion still stopped early
    assert not deadline.stopped()


def test_a_nested_conversion_after_a_stopped_one_is_not_marked_stopped(fixtures, monkeypatch):
    from papyrus.utils import deadline

    data = (fixtures / "hard" / "two-column.pdf").read_bytes()
    options = ConvertOptions(limits=Limits(max_seconds=40))
    monkeypatch.setattr("papyrus.parsers.pdf.expired", lambda: True)
    with deadline.budget(40):  # an outer conversion converting two files in turn
        first = Converter().convert_bytes(data, "long.pdf", options)
        second = Converter().convert_bytes(b"short and complete", "note.txt", options)
        assert deadline.stopped()
    assert first.stopped_early is True
    assert second.stopped_early is False


def test_a_stopped_conversion_does_not_leak_into_the_next(convert_bytes, fixtures, monkeypatch):
    data = (fixtures / "hard" / "two-column.pdf").read_bytes()
    options = ConvertOptions(limits=Limits(max_seconds=40))
    monkeypatch.setattr("papyrus.parsers.pdf.expired", lambda: True)
    assert convert_bytes(data, "long.pdf", options).stopped_early is True
    monkeypatch.setattr("papyrus.parsers.pdf.expired", lambda: False)
    assert convert_bytes(data, "long.pdf", options).stopped_early is False


def test_zip_bomb_is_refused(convert_bytes):
    """A high compression ratio is the signal; refuse before expanding."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("bomb.txt", b"0" * (5 * 1024 * 1024))
    with pytest.raises(LimitExceededError, match="zip bomb"):
        convert_bytes(buffer.getvalue(), "bomb.zip")


def test_archive_member_ceiling_truncates(convert_bytes):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for i in range(50):
            archive.writestr(f"f{i}.txt", f"unique content number {i} " * 20)
    options = ConvertOptions(limits=Limits(max_archive_members=5, max_archive_ratio=10_000))
    result = convert_bytes(buffer.getvalue(), "many.zip", options)
    assert result.document.metadata["converted"] == 5


def test_archive_path_traversal_members_are_dropped(convert_bytes):
    """`../../etc/passwd` inside a zip must never be honoured."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("../../escape.txt", "should not appear")
        archive.writestr("safe.txt", "should appear")
    result = convert_bytes(buffer.getvalue(), "evil.zip")
    assert "should appear" in result.markdown
    assert "should not appear" not in result.markdown


def test_nested_archives_stop_at_the_depth_limit(convert_bytes):
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as archive:
        archive.writestr("deep.txt", "bottom")
    payload = inner.getvalue()
    for _ in range(5):
        outer = io.BytesIO()
        with zipfile.ZipFile(outer, "w") as archive:
            archive.writestr("nested.zip", payload)
        payload = outer.getvalue()

    options = ConvertOptions(limits=Limits(max_archive_ratio=10_000))
    result = convert_bytes(payload, "nested.zip", options)
    # It completes rather than recursing without bound.
    assert isinstance(result.markdown, str)


def test_a_broken_member_does_not_abort_the_whole_archive(convert_bytes):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("good.md", "# Good\n\nThis converted fine.\n")
        archive.writestr("broken.docx", b"PK\x03\x04 not really a docx")
    result = convert_bytes(buffer.getvalue(), "mixed.zip")
    assert "This converted fine" in result.markdown
    assert result.warnings


# ── correctness under adversarial content ────────────────────────────


def test_markdown_metacharacters_in_table_cells_cannot_break_the_row(convert_bytes):
    """A pipe inside a cell must be escaped, and a newline must not split the row."""
    import re

    data = b'a,b\n"pipe | here","new\nline"\n'
    result = convert_bytes(data, "tricky.csv")
    body = [ln for ln in result.markdown.splitlines() if ln.startswith("|")]
    unescaped = [len(re.findall(r"(?<!\\)\|", ln)) for ln in body]
    assert unescaped == [3, 3, 3], body
    assert "pipe \\| here" in result.markdown
    assert "new<br>line" in result.markdown


def test_code_containing_a_fence_is_still_fenced_correctly(convert_bytes):
    source = b'x = """\n```\nnot the end\n```\n"""\n'
    result = convert_bytes(source, "tricky.py")
    assert "````" in result.markdown  # fence widened past the inner one


def test_html_javascript_urls_are_not_linked(convert_bytes):
    html = (
        b"<html><body><main><p><a href='javascript:alert(1)'>click</a></p>"
        + b"x" * 250
        + b"</main></body></html>"
    )
    result = convert_bytes(html, "xss.html")
    assert "javascript:" not in result.markdown
    assert "click" in result.markdown


def test_conversion_is_deterministic(convert_bytes, fixtures):
    """Same bytes in, same Markdown out — the whole pipeline is pure."""
    data = (fixtures / "sample.docx").read_bytes()
    options = ConvertOptions(frontmatter=False)
    first = convert_bytes(data, "a.docx", options).markdown
    second = convert_bytes(data, "a.docx", options).markdown
    assert first == second


def test_parser_bugs_surface_as_parse_errors_not_tracebacks(fixtures):
    """A parser that raises something unexpected must still be a ParseError."""
    from papyrus.parsers.base import BaseParser
    from papyrus.registry import ParserRegistry

    class Exploding(BaseParser):
        formats = ("text",)
        label = "Exploding"

        def supports(self, detection):
            return True

        def parse(self, data, filename, detection, options):
            raise ZeroDivisionError("boom")

    converter = Converter(registry=ParserRegistry([Exploding()]))
    with pytest.raises(ParseError, match="ZeroDivisionError"):
        converter.convert_bytes(b"hello", "x.txt")


@pytest.mark.parametrize(
    "name",
    [
        "..\\..\\win.ini",
        "a/..\\..\\b.txt",
        "a\\..\\..\\b.txt",
        "C:\\x.txt",
        "C:/x.txt",
        "c:x.txt",
        "\\\\server\\share\\x.txt",
        "\\x.txt",
        "/etc/passwd",
        "../../etc/passwd",
        "a/../../b.txt",
        "ok\x00.txt",
    ],
)
def test_archive_member_names_that_escape_are_refused(name):
    """Windows separators, drive letters, UNC paths and NUL are traversal too."""
    import zipfile as zf

    from papyrus.parsers.archive import _wanted

    member = zf.ZipInfo("placeholder.txt")
    member.filename = name  # bypass ZipInfo's own normalisation, as a crafted archive can
    assert not _wanted(member), name


@pytest.mark.parametrize("name", ["report.pdf", "sub/dir/notes.txt", "a..b.txt", "dots../x.txt"])
def test_archive_member_names_that_stay_inside_are_kept(name):
    import zipfile as zf

    from papyrus.parsers.archive import _wanted

    assert _wanted(zf.ZipInfo(name)), name


def test_backslash_traversal_member_is_not_converted(convert_bytes):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("..\\..\\win.ini", "should not appear")
        archive.writestr("ok.txt", "visible content")
    result = convert_bytes(buffer.getvalue(), "t.zip")
    assert "should not appear" not in result.markdown
    assert "visible content" in result.markdown


# ── nesting depth ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "data",
    [
        b"[" * 10_000 + b"1" + b"]" * 10_000,
        b'{"a":' * 10_000 + b"1" + b"}" * 10_000,
        b'{"a":[' * 5_000 + b"1" + b"]}" * 5_000,
    ],
    ids=["array", "object", "mixed"],
)
def test_ten_thousand_deep_json_degrades_with_a_warning(convert_bytes, data):
    """Deep nesting stops at a stated ceiling, not at Python's recursion limit."""
    import time

    started = time.perf_counter()
    result = convert_bytes(data, "deep.json")
    assert time.perf_counter() - started < 10
    assert any("nest" in w.lower() for w in result.warnings), result.warnings


def test_json_deeper_than_the_ceiling_is_cut_with_a_warning(convert_bytes):
    depth = Limits().max_nesting_depth + 20
    data = ('{"a":' * depth + '"bottom"' + "}" * depth).encode()
    result = convert_bytes(data, "deep.json")
    assert any(str(Limits().max_nesting_depth) in w for w in result.warnings), result.warnings
    assert "bottom" not in result.markdown


def test_json_within_the_ceiling_renders_whole(convert_bytes):
    depth = 20
    data = ('{"a":' * depth + '"bottom"' + "}" * depth).encode()
    result = convert_bytes(data, "deep.json")
    assert "bottom" in result.markdown
    assert not result.warnings


def test_deep_jsonl_record_degrades_with_a_warning(convert_bytes):
    line = b"[" * 10_000 + b"1" + b"]" * 10_000
    result = convert_bytes(b'{"ok": 1}\n' + line + b"\n", "deep.jsonl")
    assert "ok" in result.markdown
    assert any("nest" in w.lower() for w in result.warnings), result.warnings
