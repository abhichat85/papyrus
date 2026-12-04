"""Page counts: a cheap count before converting, and billable pages after.

`count_pages` answers "how many pages is this?" without parsing the
content: PDFs report their page count, decks are counted by their slide
parts, and ZIPs add up their members. It is what `/v1/inspect` returns
and what a hosted deployment uses to refuse an oversized document before
spending any compute on it. It never raises: an upload that can't be
opened simply has no count.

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

__all__ = ["WORDS_PER_PAGE", "billable_pages", "count_pages"]

WORDS_PER_PAGE = 500

_SLIDE_PART = re.compile(r"^ppt/slides/slide\d+\.xml$")


def count_pages(data: bytes, filename: str) -> int | None:
    """Pages (PDF), slides (PPTX) or the sum over a ZIP's members.

    Returns None for formats without pages, for a ZIP with no paged
    members, and for anything that can't be opened: corrupt, encrypted,
    or over the archive limits. Never raises.
    """
    try:
        return _count(data, filename, depth=0, limits=Limits())
    except Exception:
        return None


def _count(data: bytes, filename: str, depth: int, limits: Limits) -> int | None:
    if not data:
        return None
    fmt = detect(filename, data).format
    if fmt == "pdf":
        return _pdf_pages(data)
    if fmt == "pptx":
        return _slides(data)
    if fmt == "zip":
        return _zip_pages(data, depth, limits)
    return None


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


def _zip_pages(data: bytes, depth: int, limits: Limits) -> int | None:
    """Sum the paged members, with the same guards as ArchiveParser."""
    from papyrus.parsers.archive import _wanted  # the parser's own member filter

    if depth >= limits.max_recursion_depth:
        return None
    try:
        archive = zipfile.ZipFile(BytesIO(data))
    except Exception:
        return None
    with archive:
        members = [m for m in archive.infolist() if _wanted(m)][: limits.max_archive_members]
        expanded = sum(m.file_size for m in members)
        packed = sum(m.compress_size for m in members) or 1
        if expanded > limits.max_archive_bytes or expanded / packed > limits.max_archive_ratio:
            return None  # a likely zip bomb: no count, and nothing expanded

        total: int | None = None
        for member in members:
            if member.file_size > limits.max_file_bytes:
                continue
            try:
                with archive.open(member) as stream:
                    head = stream.read(8)
                # Only PDFs and zip containers (decks, nested archives) have pages.
                if not (head.startswith(b"%PDF") or head.startswith(b"PK\x03\x04")):
                    continue
                count = _count(archive.read(member), member.filename, depth + 1, limits)
            except Exception:
                continue
            if count is not None:
                total = (total or 0) + count
        return total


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
