"""Page counts: a cheap count before converting, and billable pages after.

`count_pages` answers "how many pages is this?" without parsing the
content: PDFs report their page count, decks are counted by their slide
parts, and ZIPs add up their members. It is what `/v1/inspect` returns
and what a hosted deployment uses to refuse an oversized document before
spending any compute on it. It never raises: an upload that can't be
opened simply has no count.

`estimate_pages` is the same count with each document capped at the page
and slide limits a conversion would stop at, so it predicts the
`billable_pages` of a conversion under those limits.

`billable_pages` is the usage unit, counted from a finished conversion:
pages for a PDF, slides for a deck, one page per 500 words (at least one)
for everything else, and the sum of the members for an archive.
"""

from __future__ import annotations

import math
import re
import zipfile
from io import BytesIO
from typing import TYPE_CHECKING, Any

from papyrus.config import Limits
from papyrus.detect import detect

if TYPE_CHECKING:
    from papyrus.converter import ConversionResult

__all__ = ["WORDS_PER_PAGE", "billable_pages", "count_pages", "estimate_pages"]

WORDS_PER_PAGE = 500

_SLIDE_PART = re.compile(r"^ppt/slides/slide\d+\.xml$")
# What detection can call a member that has pages; its full bytes decide.
_PAGED = ("pdf", "pptx", "zip")


def count_pages(data: bytes, filename: str) -> int | None:
    """Pages (PDF), slides (PPTX) or the sum over a ZIP's members.

    Returns None for formats without pages, for a ZIP with no paged
    members, and for anything that can't be opened: corrupt, encrypted,
    or over the archive limits. Never raises.
    """
    return _total(data, filename, Limits(), capped=False)


def estimate_pages(data: bytes, filename: str, limits: Limits) -> int | None:
    """`count_pages` with each document capped at `limits.max_pdf_pages` or
    `limits.max_slides`, and the archive guards taken from `limits`: the
    pages a conversion under `limits` would count. None where `count_pages`
    is None. Never raises.
    """
    return _total(data, filename, limits, capped=True)


def _total(data: bytes, filename: str, limits: Limits, capped: bool) -> int | None:
    try:
        documents = _count(data, filename, depth=0, limits=limits)
    except Exception:
        return None
    if not documents:
        return None
    caps = {"pages": limits.max_pdf_pages, "slides": limits.max_slides}
    return sum(min(n, caps[kind]) if capped else n for kind, n in documents)


def _count(data: bytes, filename: str, depth: int, limits: Limits) -> list[tuple[str, int]]:
    """One ("pages" | "slides", count) per paged document; empty when none."""
    if not data:
        return []
    fmt = detect(filename, data).format
    if fmt == "pdf":
        pages = _pdf_pages(data)
        return [] if pages is None else [("pages", pages)]
    if fmt == "pptx":
        slides = _slides(data)
        return [] if slides is None else [("slides", slides)]
    if fmt == "zip":
        return _zip_pages(data, depth, limits)
    return []


def _pdf_pages(data: bytes) -> int | None:
    import pymupdf

    try:
        pdf = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        return None
    try:
        if pdf.needs_pass:
            return None
        return pdf.page_count
    finally:
        pdf.close()


def _slides(data: bytes) -> int | None:
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            return sum(1 for name in archive.namelist() if _SLIDE_PART.match(name))
    except Exception:
        return None


def _zip_pages(data: bytes, depth: int, limits: Limits) -> list[tuple[str, int]]:
    """The paged members' counts, with the same guards as ArchiveParser."""
    from papyrus.parsers.archive import _wanted  # the parser's own member filter

    if depth >= limits.max_recursion_depth:
        return []
    try:
        archive = zipfile.ZipFile(BytesIO(data))
    except Exception:
        return []
    with archive:
        members = [m for m in archive.infolist() if _wanted(m)][: limits.max_archive_members]
        expanded = sum(m.file_size for m in members)
        packed = sum(m.compress_size for m in members) or 1
        if expanded > limits.max_archive_bytes or expanded / packed > limits.max_archive_ratio:
            return []  # a likely zip bomb: no count, and nothing expanded

        documents: list[tuple[str, int]] = []
        for member in members:
            if member.file_size > limits.max_file_bytes:
                continue  # the archive parser skips it unconverted, so it has no pages
            try:
                with archive.open(member) as stream:
                    head = stream.read(16)
                # Skip what can't have pages without reading it all. The
                # archive detects members by name as well as by magic, so a
                # "report.pdf" with junk before %PDF still counts here.
                if detect(member.filename, head).format not in _PAGED:
                    continue
                documents.extend(_count(archive.read(member), member.filename, depth + 1, limits))
            except Exception:
                continue
        return documents


def billable_pages(result: ConversionResult) -> int:
    """The usage a conversion counts for (see the module docstring)."""
    meta = result.document.metadata
    members = meta.get("member_counts")
    if isinstance(members, list) and members:
        return sum(_member_pages(m) for m in members if isinstance(m, dict))
    return _pages_for(meta.get("pages"), meta.get("slides"), result.document.word_count)


def _member_pages(member: dict[str, Any]) -> int:
    return _pages_for(member.get("pages"), member.get("slides"), member.get("words") or 0)


def _pages_for(pages: Any, slides: Any, words: int) -> int:
    for value in (pages, slides):
        if isinstance(value, int) and not isinstance(value, bool) and value > 0:
            return value
    return max(1, math.ceil(words / WORDS_PER_PAGE))
