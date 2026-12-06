"""Papyrus as an MCP server.

An agent with a filesystem can already read `.txt` and `.md`. It cannot
read a PDF, a deck, or a spreadsheet — those are opaque binaries, and the
usual workaround is a brittle shell pipeline the model has to reinvent
every session. This server closes that gap with one command:

    claude mcp add papyrus -- papyrus-mcp

The design constraint that shapes everything here is **context budget**. A
48-page report is ~60,000 characters; returning it whole would consume a
large fraction of the model's window and crowd out the actual task. So:

* every tool that returns document text takes `max_chars` and reports
  exactly how to fetch the next slice;
* `inspect_document` exists so an agent can find out what a file *is*, and
  how big the answer would be, before spending the tokens;
* `convert_to_file` writes Markdown to disk and returns only a receipt,
  which is the right move for anything large or for batch work.

Trust boundary: the server reads any file the user running it can read,
and writes where the agent asks. Set `PAPYRUS_MCP_ROOT` to confine every
read and write to one directory (checked after `~` expansion and symlink
resolution). Existing files are never overwritten unless the call passes
`overwrite=true`.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from papyrus import __version__
from papyrus.chunking import to_jsonl
from papyrus.config import ConvertOptions, Limits
from papyrus.converter import Converter
from papyrus.detect import detect
from papyrus.errors import PapyrusError
from papyrus.formats import listing, plugin_formats
from papyrus.utils.files import human_bytes

#: Roughly 5k tokens — a large but not ruinous slice of an agent's window.
DEFAULT_MAX_CHARS = 20_000
#: `max_chars` below this is raised to it: a smaller slice is mostly footer.
MIN_MAX_CHARS = 1_000
#: Directory listings can be enormous; cap what one call will walk.
MAX_BATCH_FILES = 200

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".next", "dist", "build"}
#: When set, every path a tool reads or writes must resolve inside this directory.
ROOT_ENV = "PAPYRUS_MCP_ROOT"


class Refused(Exception):
    """A path the server will not touch. Raised as an MCP tool error."""


class Failed(Exception):
    """A call that did nothing useful: no such file, or a file that cannot be
    converted. Raised as an MCP tool error, so the host sees `isError`."""


@dataclass
class _Slice:
    text: str
    truncated: bool
    total: int
    end: int


def _cut(text: str, offset: int, max_chars: int) -> _Slice:
    """Take a window of text, preferring to break at a line boundary."""
    total = len(text)
    if offset >= total:
        return _Slice("", False, total, total)
    end = min(offset + max_chars, total)
    if end < total:
        # Back up to the last blank line so a slice starts at a block.
        boundary = text.rfind("\n\n", offset + max_chars // 2, end)
        if boundary != -1:
            end = boundary
    return _Slice(text[offset:end], end < total, total, end)


def _root() -> Path | None:
    """The confinement root from `PAPYRUS_MCP_ROOT`, resolved; None when unset."""
    raw = os.environ.get(ROOT_ENV, "").strip()
    return Path(raw).expanduser().resolve() if raw else None


def _inside_root(resolved: Path) -> bool:
    root = _root()
    return root is None or resolved == root or resolved.is_relative_to(root)


def _resolve(path: str) -> Path:
    """An absolute, symlink-free path, refused when it leaves the root."""
    resolved = Path(path).expanduser()
    if not resolved.is_absolute():
        resolved = Path.cwd() / resolved
    resolved = resolved.resolve()
    if not _inside_root(resolved):
        raise Refused(f"Refused: {resolved} is outside {ROOT_ENV} ({_root()}).")
    return resolved


def _writable(target: Path, overwrite: bool) -> Path:
    """Check one output file before writing it.

    `lexists` sees a dangling symlink too, so nothing is written through a
    link without `overwrite=true`; with it, the link's real target must
    still be inside the root.
    """
    if os.path.lexists(target):
        if not overwrite:
            raise Refused(f"Refused: {target} already exists. Pass overwrite=true to replace it.")
        if not _inside_root(target.resolve()):
            raise Refused(f"Refused: {target} points outside {ROOT_ENV} ({_root()}).")
    return target


def _tool_error(exc: Exception) -> Exception:
    from mcp.server.mcpserver.exceptions import ToolError

    return ToolError(str(exc))


def _file(path: str) -> Path:
    """A readable file inside the root, or a tool error that says why not."""
    try:
        target = _resolve(path)
    except Refused as exc:
        raise _tool_error(exc) from None
    if not target.is_file():
        raise _tool_error(Failed(f"Not a file: {target}"))
    return target


def _convert(engine: Converter, target: Path, options: ConvertOptions) -> Any:
    try:
        return engine.convert(target, options)
    except PapyrusError as exc:
        raise _tool_error(Failed(f"Could not convert {target.name}: {exc}")) from None


def build_server(converter: Converter | None = None) -> Any:
    """Construct the MCP server. Separated from `main` so tests can drive it."""
    from mcp.server.mcpserver import MCPServer

    engine = converter or Converter()

    server = MCPServer(
        name="papyrus",
        title="Papyrus — universal document ingestion",
        version=__version__,
        instructions=(
            "Converts any document into clean Markdown so you can read it.\n\n"
            "Handles PDF, Word, PowerPoint, Excel, HTML, EPUB, email, Jupyter "
            "notebooks, CSV/JSON, RTF, images and ZIP archives.\n\n"
            "Start with `inspect_document` when you do not know what a file is "
            "or how large it is — it is cheap and tells you whether reading the "
            "whole thing is worth the context. Use `convert_document` to read a "
            "file directly, `convert_to_file` for anything large or for batches, "
            "and `convert_to_chunks` when you are building a retrieval index."
        ),
    )

    # ── inspect ──────────────────────────────────────────────────
    @server.tool(
        title="Inspect a document",
        description=(
            "Identify a file and report what converting it would cost, without "
            "returning its text. Use this first when a file's type or size is "
            "unknown. Returns the detected format (from magic bytes, not the "
            "file extension), page/sheet/slide counts, word count, the size of "
            "the Markdown that conversion would produce, and any warnings."
        ),
    )
    def inspect_document(path: str) -> str:
        """Identify a document and estimate the cost of reading it."""
        target = _file(path)

        data = target.read_bytes()
        detection = detect(target.name, data)
        try:
            result = engine.convert_bytes(data, target.name)
        except PapyrusError as exc:
            return json.dumps(
                {
                    "path": str(target),
                    "format": detection.format,
                    "size": human_bytes(len(data)),
                    "convertible": False,
                    "error": str(exc),
                },
                indent=2,
            )

        counts: dict[str, int] = {}
        for block in result.document.blocks:
            counts[block.type] = counts.get(block.type, 0) + 1

        payload = {
            "path": str(target),
            "format": detection.format,
            "detected_via": detection.via,
            "size": human_bytes(len(data)),
            "title": result.document.title,
            "convertible": True,
            "markdown_characters": len(result.markdown),
            "approx_tokens": len(result.markdown) // 4,
            "words": result.document.word_count,
            "structure": counts,
            "metadata": {k: v for k, v in result.document.metadata.items() if not k.startswith("_")},
            "warnings": result.warnings,
            "reads_in_one_call": len(result.markdown) <= DEFAULT_MAX_CHARS,
        }
        return json.dumps(payload, indent=2, default=str)

    # ── convert ──────────────────────────────────────────────────
    @server.tool(
        title="Convert a document to Markdown",
        description=(
            "Read any document as Markdown. Structure is preserved: headings, "
            "tables, lists, code blocks, and page markers you can cite. "
            "Long documents are returned in slices of `max_chars` characters "
            "(at least 1,000) — the footer tells you the exact call to make for "
            "the next one. For very large files prefer `convert_to_file`. "
            "OCR (`ocr=true`) reads scanned pages and images locally; it needs "
            "`papyrus-engine[ocr]` and the Tesseract binary, and warns instead of "
            "failing when either is missing."
        ),
    )
    def convert_document(
        path: str,
        offset: int = 0,
        max_chars: int = DEFAULT_MAX_CHARS,
        include_frontmatter: bool = False,
        include_page_markers: bool = True,
        ocr: bool = False,
    ) -> str:
        """Convert one document and return a slice of its Markdown."""
        target = _file(path)
        options = ConvertOptions(
            frontmatter=include_frontmatter,
            page_anchors=include_page_markers,
            images="placeholder",
            ocr=ocr,
        )
        result = _convert(engine, target, options)

        offset = max(0, offset)
        window = _cut(result.markdown, offset, max(MIN_MAX_CHARS, max_chars))
        if offset and offset >= window.total:
            return (
                f"[Papyrus: offset {offset} is past the end; the Markdown of {target.name} "
                f"is {window.total} characters. Start again from offset=0.]"
            )
        parts = [window.text]

        if window.truncated:
            parts.append(
                f"\n\n---\n[Papyrus: showing characters {offset}-{window.end} of "
                f"{window.total}. Continue with "
                f'convert_document(path="{path}", offset={window.end}), or use '
                f"convert_to_file to write the whole document to disk.]"
            )
        if result.warnings:
            parts.append("\n[Papyrus notes: " + "; ".join(result.warnings) + "]")
        return "".join(parts)

    # ── convert to file ──────────────────────────────────────────
    @server.tool(
        title="Convert documents to Markdown files",
        description=(
            "Convert a file, or every file in a folder, and write the Markdown "
            "to disk instead of returning it. Returns a short receipt listing "
            "what was written. This is the right tool for large documents and "
            "for batches — it costs almost no context, and you can then read "
            "only the parts you need. An existing output file is left alone "
            "(and listed in the receipt) unless `overwrite=true`. "
            "OCR (`ocr=true`) reads scanned pages and images locally; it needs "
            "`papyrus-engine[ocr]` and the Tesseract binary, and warns instead of "
            "failing when either is missing."
        ),
    )
    def convert_to_file(
        path: str,
        output_dir: str,
        recursive: bool = False,
        include_chunks: bool = False,
        ocr: bool = False,
        overwrite: bool = False,
    ) -> str:
        """Convert a file or folder to Markdown on disk."""
        try:
            source = _resolve(path)
            destination = _resolve(output_dir)
        except Refused as exc:
            raise _tool_error(exc) from None

        if source.is_file():
            targets = [source]
        elif source.is_dir():
            pattern = "**/*" if recursive else "*"
            targets = [
                p
                for p in sorted(source.glob(pattern))
                if p.is_file() and not any(part in SKIP_DIRS for part in p.parts)
            ][:MAX_BATCH_FILES]
        else:
            raise _tool_error(Failed(f"Not found: {source}"))

        if not targets:
            raise _tool_error(Failed(f"No files to convert in {source}"))

        options = ConvertOptions(chunk=include_chunks, images="placeholder", ocr=ocr)
        written: list[str] = []
        failed: list[str] = []
        skipped: list[str] = []
        used: set[str] = set()

        for target in targets:
            if not _inside_root(target.resolve()):
                # A symlink in the folder that leads out of the root.
                failed.append(f"{target.name}: outside {ROOT_ENV}")
                continue
            try:
                result = engine.convert(target, options)
            except PapyrusError as exc:
                failed.append(f"{target.name}: {exc}")
                continue

            stem = target.stem
            if stem in used:
                stem = f"{target.stem}-{target.suffix.lstrip('.')}"
            counter = 2
            while stem in used:
                stem = f"{target.stem}-{counter}"
                counter += 1
            used.add(stem)

            outputs = [destination / f"{stem}.md"]
            if result.chunks:
                outputs.append(destination / f"{stem}.chunks.jsonl")
            try:
                for output in outputs:
                    _writable(output, overwrite)
            except Refused as exc:
                skipped.append(f"{target.name}: {exc}")
                continue
            paths = result.write(destination, stem=stem)
            written.append(f"{target.name} -> {paths['markdown'].name} ({result.document.word_count} words)")

        lines = [f"Wrote {len(written)} file(s) to {destination}"]
        lines.extend(f"  {entry}" for entry in written[:50])
        if len(written) > 50:
            lines.append(f"  ... and {len(written) - 50} more")
        if skipped:
            lines.append(f"Not overwritten ({len(skipped)}; pass overwrite=true to replace):")
            lines.extend(f"  {entry}" for entry in skipped[:20])
        if failed:
            lines.append(f"Failed ({len(failed)}):")
            lines.extend(f"  {entry}" for entry in failed[:20])
        if failed and not written and not skipped:
            # Nothing converted at all: a failure, as the CLI's exit code 1 is.
            raise _tool_error(Failed("\n".join(lines)))
        return "\n".join(lines)

    # ── chunks ───────────────────────────────────────────────────
    @server.tool(
        title="Convert a document to retrieval chunks",
        description=(
            "Split a document into embedding-ready chunks. Each chunk carries "
            "the heading path it sits under and the page it came from, so a "
            "retrieved fragment can still cite its source. Tables are never "
            "split from their header row and code blocks keep their fences. "
            "Returns JSON Lines, up to `max_chars` characters (at least 1,000); "
            "write them all to disk with `save_to` for large "
            "documents (an existing file is replaced only with `overwrite=true`). "
            "OCR (`ocr=true`) reads scanned pages and images locally; it needs "
            "`papyrus-engine[ocr]` and the Tesseract binary, and warns instead of "
            "failing when either is missing."
        ),
    )
    def convert_to_chunks(
        path: str,
        chunk_size: int = 1200,
        chunk_overlap: int = 120,
        save_to: str = "",
        max_chars: int = DEFAULT_MAX_CHARS,
        ocr: bool = False,
        overwrite: bool = False,
    ) -> str:
        """Convert a document into chunks suitable for a vector index."""
        target = _file(path)
        try:
            out = _writable(_resolve(save_to), overwrite) if save_to else None
        except Refused as exc:
            raise _tool_error(exc) from None

        options = ConvertOptions(
            frontmatter=False,
            chunk=True,
            chunk_size=max(200, chunk_size),
            chunk_overlap=max(0, chunk_overlap),
            ocr=ocr,
        )
        result = _convert(engine, target, options)

        payload = to_jsonl(result.chunks)
        tokens = sum(c.token_estimate for c in result.chunks)

        if out is not None:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload, encoding="utf-8")
            return f"Wrote {len(result.chunks)} chunks (~{tokens:,} tokens) to {out}"

        window = _cut(payload, 0, max(MIN_MAX_CHARS, max_chars))
        header = f"{len(result.chunks)} chunks, ~{tokens:,} tokens total\n\n"
        if window.truncated:
            return (
                header
                + window.text
                + f"\n\n[Papyrus: truncated at {window.end} of {window.total} characters. "
                f'Call again with save_to="chunks.jsonl" to write them all to disk.]'
            )
        return header + window.text

    # ── formats ──────────────────────────────────────────────────
    @server.tool(
        title="List supported formats",
        description="Every file format Papyrus can convert, what it recovers from each, and what it refuses.",
    )
    def list_supported_formats() -> str:
        """List the formats this server can read, and the ones it refuses."""
        registered = engine.supported_formats()
        lines = [f"Papyrus {__version__}: what it reads", ""]
        for family in listing(registered)["families"]:
            line = f"- {family['family']} [{family['status_label']}]: {', '.join(family['extensions'])}"
            lines.append(f"{line}. {family['notes']}" if family["notes"] else line)
        lines.extend(
            f"- {label} [Supported, plugin]: {fmt}" for fmt, label in plugin_formats(registered).items()
        )
        lines.append("")
        lines.append(f"Maximum file size: {human_bytes(Limits().max_file_bytes)}")
        return "\n".join(lines)

    return server


def main(argv: list[str] | None = None) -> None:
    """Console entry point: `papyrus-mcp`."""
    import argparse

    parser = argparse.ArgumentParser(
        prog="papyrus-mcp",
        description="Papyrus MCP server. Speaks MCP over stdio; add it to an MCP host "
        "rather than running it by hand.",
    )
    # Unknown flags are ignored, not fatal: a host or wrapper may pass extras, and
    # exiting 2 would stop the server starting. stdout carries MCP, so note on stderr.
    _, unknown = parser.parse_known_args(argv)
    if unknown:
        print(f"papyrus-mcp: ignoring unknown arguments: {' '.join(unknown)}", file=sys.stderr)
    build_server().run(transport="stdio")


if __name__ == "__main__":
    main()
