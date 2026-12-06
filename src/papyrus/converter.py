"""The engine's front door.

    from papyrus import convert
    result = convert("report.pdf")
    print(result.markdown)

Everything above this line is machinery; this is the whole public API.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from papyrus.chunking import Chunk, chunk_document, to_jsonl
from papyrus.config import ConvertOptions
from papyrus.detect import Detection, detect
from papyrus.errors import FileTooLargeError, NotAFileError, PapyrusError, ParseError
from papyrus.ir import SCHEMA_VERSION, Document
from papyrus.naming import sanitize_stem
from papyrus.registry import ParserRegistry, default_registry
from papyrus.renderers.markdown import MarkdownRenderer
from papyrus.utils.deadline import budget, stopped
from papyrus.utils.files import safe_name

# The options that change what a conversion outputs, as the manifest
# records them. Limits and asset paths are deployment detail, not output.
_MANIFEST_OPTIONS = (
    "frontmatter",
    "page_anchors",
    "images",
    "table_format",
    "chunk",
    "chunk_size",
    "chunk_overlap",
    "ocr",
    "include_hidden_sheets",
    "spreadsheet_values",
)


def utc_now() -> str:
    """The current UTC time, ISO-8601 to the second: the manifest's `converted_at`."""
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _output_options(options: ConvertOptions) -> dict[str, Any]:
    return {name: getattr(options, name) for name in _MANIFEST_OPTIONS}


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _paged(meta: dict[str, Any], key: str) -> int | None:
    """pages/slides for the manifest. An archive with none sums to 0 in the
    IR; the manifest says None there, as `count_pages` does."""
    value = _count(meta.get(key))
    if value == 0 and "member_counts" in meta:
        return None
    return value


@dataclass
class ConversionResult:
    """Everything one conversion produced."""

    markdown: str
    document: Document
    detection: Detection
    chunks: list[Chunk] = field(default_factory=list)
    duration_ms: int = 0
    # ISO-8601 UTC to the second. Recorded in the manifest only: the Markdown
    # carries no clock, so the same bytes always give the same Markdown.
    converted_at: str = ""
    options: ConvertOptions = field(default_factory=ConvertOptions)
    # True when the time budget (Limits.max_seconds) cut a PDF or an archive
    # short. The output is still well formed and a warning says how far it got.
    stopped_early: bool = False
    # True when a page or slide limit (not the time budget) stopped a PDF or a
    # deck early, anywhere in the document, archive members included.
    truncated: bool = False

    # ── convenience ──────────────────────────────────────────────
    @property
    def title(self) -> str | None:
        return self.document.title

    @property
    def warnings(self) -> list[str]:
        return self.document.warnings

    @property
    def format(self) -> str:
        return self.detection.format

    def summary(self, outputs: list[str] | None = None) -> dict[str, Any]:
        """The manifest: what was converted, how, and what came out.

        Written as `manifest.json` in a bundle and returned by
        `include=manifest`. Keys are only ever added, never removed, so
        existing readers keep working. `outputs` names the files in the
        package this manifest describes.
        """
        from papyrus import __version__

        meta = self.document.metadata
        words = self.document.word_count
        blocks = len(self.document.blocks)
        return {
            # The original keys, kept for existing manifest.json readers.
            "filename": self.document.source.filename,
            "format": self.detection.format,
            "detected_via": self.detection.via,
            "title": self.document.title,
            "blocks": blocks,
            "words": words,
            "characters": len(self.markdown),
            "assets": len(self.document.assets),
            "chunks": len(self.chunks),
            "warnings": self.document.warnings,
            "duration_ms": self.duration_ms,
            # Added in 1.0.
            "schema_version": SCHEMA_VERSION,
            "engine_version": __version__,
            "sha256": self.document.source.sha256,
            "converted_at": self.converted_at,
            "options": _output_options(self.options),
            "pages": _paged(meta, "pages"),
            "slides": _paged(meta, "slides"),
            "word_count": words,
            "block_count": blocks,
            "outputs": list(outputs or []),
            "truncated": self.truncated,
        }

    def write(self, out_dir: str | Path, stem: str | None = None) -> dict[str, Path]:
        """Write the bundle: Markdown, IR, chunks and extracted assets."""
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = stem or sanitize_stem(Path(safe_name(self.document.source.filename, "document")).stem)

        written: dict[str, Path] = {}
        md_path = out_dir / f"{stem}.md"
        md_path.write_text(self.markdown, encoding="utf-8")
        written["markdown"] = md_path

        if self.chunks:
            chunks_path = out_dir / f"{stem}.chunks.jsonl"
            chunks_path.write_text(to_jsonl(self.chunks), encoding="utf-8")
            written["chunks"] = chunks_path

        assets = [a for a in self.document.assets if a.data]
        if assets:
            asset_dir = out_dir / "assets"
            asset_dir.mkdir(exist_ok=True)
            for asset in assets:
                (asset_dir / safe_name(asset.filename, asset.asset_id)).write_bytes(asset.data)
            written["assets"] = asset_dir
        return written

    def write_ir(self, path: str | Path) -> Path:
        path = Path(path)
        path.write_text(self.document.to_json(), encoding="utf-8")
        return path


class Converter:
    """Detect → parse → render. Reusable and thread-safe once constructed."""

    def __init__(
        self,
        registry: ParserRegistry | None = None,
        options: ConvertOptions | None = None,
    ) -> None:
        self.registry = registry or default_registry()
        self.options = options or ConvertOptions()

    # ── entry points ─────────────────────────────────────────────
    def convert_bytes(
        self,
        data: bytes,
        filename: str = "document",
        options: ConvertOptions | None = None,
    ) -> ConversionResult:
        options = options or self.options
        started = time.perf_counter()

        limit = options.limits.max_file_bytes
        if len(data) > limit:
            raise FileTooLargeError(
                f"File is {len(data):,} bytes; the limit is {limit:,} "
                "(raise PAPYRUS_MAX_FILE_BYTES, or pass --max-mb on the command line, to change it)."
            )
        if not data:
            raise ParseError("File is empty.")

        detection = detect(filename, data)
        parser = self.registry.get(detection)

        try:
            with budget(options.limits.max_seconds):
                document = parser.parse(data, filename, detection, options)
                stopped_early = stopped()
        except PapyrusError:
            raise
        except Exception as exc:  # a parser bug must not look like a user error
            raise ParseError(
                f"{parser.label or type(parser).__name__} failed on '{filename}': {type(exc).__name__}: {exc}"
            ) from exc

        converted_at = utc_now()
        markdown = MarkdownRenderer(options).render(document)
        chunks = chunk_document(document, options) if options.chunk else []

        return ConversionResult(
            markdown=markdown,
            document=document,
            detection=detection,
            chunks=chunks,
            duration_ms=int((time.perf_counter() - started) * 1000),
            converted_at=converted_at,
            options=options,
            stopped_early=stopped_early,
            truncated=bool(document.metadata.get("truncated")),
        )

    def convert(self, path: str | Path, options: ConvertOptions | None = None) -> ConversionResult:
        path = Path(path)
        if not path.is_file():
            raise NotAFileError(f"Not a file: {path}")
        return self.convert_bytes(path.read_bytes(), path.name, options)

    # ── introspection ────────────────────────────────────────────
    def supported_formats(self) -> dict[str, str]:
        return self.registry.supported_formats()


# ── module-level shortcuts ───────────────────────────────────────────

_default: Converter | None = None


def _shared() -> Converter:
    global _default
    if _default is None:
        _default = Converter()
    return _default


def convert(path: str | Path, options: ConvertOptions | None = None) -> ConversionResult:
    """Convert a file on disk."""
    return _shared().convert(path, options)


def convert_bytes(
    data: bytes, filename: str = "document", options: ConvertOptions | None = None
) -> ConversionResult:
    """Convert an in-memory file."""
    return _shared().convert_bytes(data, filename, options)


def to_markdown(path: str | Path, **kwargs: Any) -> str:
    """One-liner: file path in, Markdown string out."""
    options = ConvertOptions(**kwargs) if kwargs else None
    return convert(path, options).markdown
