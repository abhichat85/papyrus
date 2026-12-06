"""Conversion options and resource guards.

Papyrus accepts arbitrary, untrusted files. Every limit here exists to
stop a hostile or merely enormous document from taking the process down:
zip bombs, million-cell spreadsheets, 10k-page PDFs, deeply nested
archives. Defaults are generous for a laptop and safe for a server.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Literal

ImageMode = Literal["extract", "reference", "placeholder", "omit"]


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.environ[name])
    except (KeyError, ValueError):
        return default


@dataclass
class Limits:
    """Hard ceilings enforced during parsing."""

    max_file_bytes: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_FILE_BYTES", 50 * 1024 * 1024))
    max_pdf_pages: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_PDF_PAGES", 2000))
    max_slides: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_SLIDES", 1000))
    max_sheet_rows: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_SHEET_ROWS", 20000))
    max_sheet_cols: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_SHEET_COLS", 256))
    max_table_cells: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_TABLE_CELLS", 1_000_000))
    max_csv_rows: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_CSV_ROWS", 50000))
    max_archive_members: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_ARCHIVE_MEMBERS", 500))
    max_archive_ratio: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_ARCHIVE_RATIO", 200))
    max_archive_bytes: int = field(
        default_factory=lambda: _int_env("PAPYRUS_MAX_ARCHIVE_BYTES", 400 * 1024 * 1024)
    )
    max_recursion_depth: int = 3
    # Levels of JSON nesting rendered as headings and lists. Deeper values
    # are left out with a warning; a document nested far deeper than this is
    # shown verbatim instead of being parsed, so nothing recurses to
    # Python's own limit.
    max_nesting_depth: int = 64
    max_assets: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_ASSETS", 500))
    # Wall-clock budget for one conversion; 0 means none. When it runs out,
    # PDFs stop at the page they reached and archives at the file they
    # reached, each with a warning. A hosted engine sets it below its
    # platform's request timeout (see deploy/cloudrun.sh).
    max_seconds: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_SECONDS", 0))
    min_asset_bytes: int = 2048  # skip spacer gifs / bullet glyphs


@dataclass
class ConvertOptions:
    """Everything that changes what the Markdown looks like."""

    # ── Markdown shaping ─────────────────────────────────────────
    frontmatter: bool = True
    page_anchors: bool = True  # <!-- page: 3 --> comments for citation
    heading_offset: int = 0
    detect_headings: bool = True  # infer headings in unstructured sources (PDF)
    table_format: Literal["pipe", "html", "csv"] = "pipe"
    keep_page_breaks: bool = True
    wrap_width: int = 0  # 0 = no hard wrapping

    # ── Assets ───────────────────────────────────────────────────
    images: ImageMode = "reference"
    asset_dir: str = "assets"

    # ── Agent-ready extras ───────────────────────────────────────
    chunk: bool = False
    chunk_size: int = 1200  # target characters per chunk
    chunk_overlap: int = 120

    # ── Behaviour ────────────────────────────────────────────────
    ocr: bool = False
    include_hidden_sheets: bool = False
    # Spreadsheets show what a cell displays (5%, $1,200) by default: that is
    # what a reader sees. "stored" gives the underlying values (0.05, 1200)
    # for callers who will compute with them.
    spreadsheet_values: Literal["displayed", "stored"] = "displayed"
    include_speaker_notes: bool = True
    limits: Limits = field(default_factory=Limits)

    def __post_init__(self) -> None:
        # A typo here would otherwise be silently treated as some default.
        for name, allowed in (
            ("images", ("extract", "reference", "placeholder", "omit")),
            ("table_format", ("pipe", "html", "csv")),
            ("spreadsheet_values", ("displayed", "stored")),
        ):
            value = getattr(self, name)
            if value not in allowed:
                raise ValueError(f"{name} must be one of {', '.join(allowed)}, not {value!r}")
        if self.chunk_size <= 0:
            raise ValueError(f"chunk_size must be a positive number of characters, not {self.chunk_size}")
        if self.chunk_overlap < 0:
            raise ValueError(f"chunk_overlap must not be negative, not {self.chunk_overlap}")

    def with_(self, **kwargs: object) -> ConvertOptions:
        from dataclasses import replace

        return replace(self, **kwargs)  # type: ignore[arg-type]
