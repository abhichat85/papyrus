"""Regexes applied to input-derived text must run in linear time.

A cell, a line or a span comes straight out of a hostile file, so a pattern
that backtracks super-linearly is a denial of service that no time budget
can stop: `re` holds the GIL inside one C call and the cooperative deadline
is only checked between pages and members.

Every adversarial string here is sized so a quadratic pattern takes whole
seconds while a linear one takes about a millisecond. A regression is slow,
never a hang: the inputs are bounded, so the worst case is a few seconds.
"""

from __future__ import annotations

import re
import time

import pytest

from papyrus.parsers import data as data_parser
from papyrus.parsers import pdf as pdf_parser
from papyrus.parsers import text as text_parser
from papyrus.utils import sanitize, tables

N = 20_000
BOUND = 0.25  # seconds; the linear patterns take ~1 ms on these inputs

RISKY = [
    # (id, callable, adversarial input)
    ("tables._NUMERIC digits", tables._NUMERIC.match, "9" * N + "!"),
    ("tables._NUMERIC paren", tables._NUMERIC.match, "(" + "9" * N + "x"),
    ("tables._NUMERIC commas", tables._NUMERIC.match, "9," * (N // 2) + "x"),
    ("tables._NUMERIC dot", tables._NUMERIC.match, "9" * N + ".9!"),
    ("tables.is_numeric", tables.is_numeric, "9" * N + "!"),
    ("text._BULLET", text_parser._BULLET.match, "-" + " " * N + "x\ny"),
    ("text._ORDERED", text_parser._ORDERED.match, "1." + " " * N + "x\ny"),
    ("text._SETEXT", text_parser._SETEXT.match, "=" * N + "x"),
    ("text._TIMING spaces", text_parser._TIMING.match, " " * N + "1"),
    ("text._TIMING arrow", text_parser._TIMING.match, "00:01.000" + " " * N + "-->"),
    ("text._VTT_VOICE", lambda s: text_parser._VTT_VOICE.sub("", s), "<v" + " " * N + "x"),
    ("text._VTT_VOICE many", lambda s: text_parser._VTT_VOICE.sub("", s), "<v " * (N // 3)),
    ("text._VTT_TAG", lambda s: text_parser._VTT_TAG.sub("", s), "<" + "a" * N),
    ("pdf._BULLET_LINE", pdf_parser._BULLET_LINE.match, "-" + " " * N + "x\ny"),
    ("pdf._NUMBER_LINE", pdf_parser._NUMBER_LINE.match, "1." + " " * N + "x\ny"),
    ("pdf._PAGE_NUMBER spaces", pdf_parser._PAGE_NUMBER.match, "1" + " " * N + "x"),
    ("pdf._PAGE_NUMBER slash", pdf_parser._PAGE_NUMBER.match, "1 /" + " " * N + "x"),
    ("pdf._PAGE_NUMBER page", pdf_parser._PAGE_NUMBER.match, "page" + " " * N + "x"),
    ("data._STRING", lambda s: data_parser._STRING.sub("", s), '"' + "\\a" * (N // 2)),
    ("data._STRING quotes", lambda s: data_parser._STRING.sub("", s), '"\\"' * (N // 3)),
    ("sanitize._CM_OPEN attrs", sanitize._CM_OPEN.match, "<a" + " b" * (N // 2) + " ="),
    ("sanitize._CM_OPEN value", sanitize._CM_OPEN.match, '<a b="' + "x" * N),
    ("sanitize._BROWSER_TAG", sanitize._BROWSER_TAG.match, "<a" + " b=c" * (N // 4)),
    ("sanitize._BROWSER_TAG quote", sanitize._BROWSER_TAG.match, "<a b='>' " * (N // 9)),
    ("sanitize._AUTOLINK", sanitize._AUTOLINK.match, "<http:" + "a" * N),
    ("sanitize._EMAIL_AUTOLINK", sanitize._EMAIL_AUTOLINK.match, "<a@" + "b-" * (N // 2)),
    ("sanitize._EMAIL_AUTOLINK dots", sanitize._EMAIL_AUTOLINK.match, "<a@" + "b." * (N // 2)),
    ("sanitize._CONTAINER", sanitize._CONTAINER.match, "> - " * (N // 4) + "x"),
    ("sanitize._FENCE_OPEN", sanitize._FENCE_OPEN.match, "`" * N + "`x`"),
]


@pytest.mark.parametrize(("fn", "value"), [(fn, value) for _, fn, value in RISKY], ids=[r[0] for r in RISKY])
def test_regex_is_linear_on_adversarial_input(fn, value):
    fn("warm up")
    started = time.perf_counter()
    fn(value)
    elapsed = time.perf_counter() - started
    assert elapsed < BOUND, f"{elapsed:.3f}s on a {len(value)}-char adversarial string"


@pytest.mark.parametrize(
    "value",
    [
        "0",
        "42",
        "-42",
        "1,234",
        "1,234,567.89",
        "-1,234.5",
        ".5",
        "-.5",
        "3.14",
        "12%",
        "12.5 %",
        "-3%",
        "$1,234.50",
        "$-5",
        "(1,234)",
        "(12.5)",
        "(5",
        "  7  ",
    ],
)
def test_is_numeric_accepts_real_numbers(value):
    assert tables.is_numeric(value)


@pytest.mark.parametrize(
    "value",
    ["", "abc", "1.", "1,234,", "1.2.3", "12%%", "$", "()", "1e5", "N/A", "12 34", "--1", "Q1 2024"],
)
def test_is_numeric_rejects_non_numbers(value):
    assert not tables.is_numeric(value)


def test_overlong_cell_is_never_numeric():
    assert tables.is_numeric("9" * tables.MAX_NUMERIC_LENGTH)
    assert not tables.is_numeric("9" * (tables.MAX_NUMERIC_LENGTH + 1))


def test_alignment_and_header_still_use_numbers():
    assert tables.alignments(["Item", "Cost"], [["a", "$1,200"], ["b", "(30)"]]) == ["---", "---:"]
    # An overlong digit run is text, so it does not force right alignment.
    assert tables.alignments(["Item", "Code"], [["a", "9" * 500]]) == ["---", "---"]
    header, body = tables.split_header([["Name", "Score"], ["x", "1"]])
    assert header == ["Name", "Score"] and body == [["x", "1"]]
    header, _ = tables.split_header([["Name", "2024"], ["x", "1"]])
    assert header is None


def test_list_and_page_patterns_keep_their_groups():
    assert text_parser._BULLET.match("-   foo  ").group(1) == "foo  "
    assert text_parser._BULLET.match("-   ").group(1) == ""
    assert text_parser._ORDERED.match("12) bar").group(2) == "bar"
    assert pdf_parser._BULLET_LINE.match("• item one").group(1) == "item one"
    assert pdf_parser._BULLET_LINE.match("- item\n").group(1) == "item"
    assert pdf_parser._NUMBER_LINE.match("3. step").group(2) == "step"
    for page in ("12", "Page 3", "page 3 / 10", "  4/9  ", "7 "):
        assert pdf_parser._PAGE_NUMBER.match(page), page
    for not_page in ("12a", "Page", "3 of 10", "1/"):
        assert not pdf_parser._PAGE_NUMBER.match(not_page), not_page


def test_xlsx_cell_of_digits_converts_quickly():
    """The tester's end-to-end case, shrunk: a long digit cell in a CSV."""
    from papyrus.converter import convert_bytes

    data = ("h1,h2\n" + "9" * N + "!,x\n").encode()
    started = time.perf_counter()
    result = convert_bytes(data, "redos.csv")
    assert time.perf_counter() - started < 2
    assert "h1" in result.markdown


def test_audit_covers_every_pattern_in_the_tables_module():
    """Guard the audit: a new pattern in tables.py should get a case above."""
    with open(tables.__file__, encoding="utf-8") as handle:
        assert len(re.findall(r"re\.compile\(", handle.read())) == 1
