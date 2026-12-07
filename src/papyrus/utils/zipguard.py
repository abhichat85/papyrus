"""Expansion guards for formats that are ZIP files underneath.

DOCX, PPTX, XLSX and EPUB are ZIP containers, so the zip bomb that
`ArchiveParser` refuses can arrive dressed as a Word document instead: a
135 KB `.docx` whose `document.xml` inflates to 34 MB of paragraphs. The
libraries that read these formats inflate whatever the container holds, so
the check has to run on the central directory before they are handed the
bytes.

The ratio test is per part, only for the markup the readers parse (XML,
relationships, XHTML, the EPUB package and table of contents), and only
for parts over a megabyte. A whole container's ratio is the wrong signal
in both directions: an ordinary, nearly empty `.docx` already reaches
about 24:1 (its `styles.xml` compresses very well), while one stored image
dilutes a bomb's ratio to nothing. Media is left to the total-size check
and to the image guards: a mostly white scan honestly compresses past
200:1, and refusing the whole document over it would be wrong. The same
1 MB floor protects EPUB images in `parsers/epub.py`.
"""

from __future__ import annotations

import zipfile

from papyrus.config import Limits
from papyrus.errors import LimitExceededError
from papyrus.utils.files import human_bytes

#: Parts at or under this size are never refused for their ratio alone.
RATIO_FLOOR_BYTES = 1024 * 1024
#: The parts whose ratio is judged: the markup a reader parses.
MARKUP_SUFFIXES = (".xml", ".rels", ".xhtml", ".html", ".htm", ".opf", ".ncx")


def check_container(
    archive: zipfile.ZipFile, limits: Limits, label: str, *, check_ratio: bool = True
) -> None:
    """Refuse a container that would expand past the limits once read.

    Uses only the sizes the central directory declares; nothing is
    inflated. A part cannot inflate past its declared size, because
    `zipfile` stops at it and then fails the CRC check.
    """
    parts = archive.infolist()
    expanded = sum(part.file_size for part in parts)
    if expanded > limits.max_archive_bytes:
        raise LimitExceededError(
            f"{label} expands to {human_bytes(expanded)}, over the "
            f"{human_bytes(limits.max_archive_bytes)} ceiling."
        )
    if not check_ratio:
        return
    for part in parts:
        if part.file_size <= RATIO_FLOOR_BYTES or not part.filename.lower().endswith(MARKUP_SUFFIXES):
            continue
        ratio = part.file_size / max(part.compress_size, 1)
        if ratio > limits.max_archive_ratio:
            raise LimitExceededError(
                f"{label} part '{part.filename}' has a compression ratio of {int(ratio)}:1, over the "
                f"{limits.max_archive_ratio}:1 limit — refusing a likely zip bomb."
            )


def check_container_bytes(data: bytes, limits: Limits, label: str, *, check_ratio: bool = True) -> None:
    """`check_container` for raw bytes. Bytes that are not a ZIP pass, so the
    format's own reader reports them in its own words."""
    from io import BytesIO

    try:
        archive = zipfile.ZipFile(BytesIO(data))
    except Exception:
        return
    with archive:
        check_container(archive, limits, label, check_ratio=check_ratio)
