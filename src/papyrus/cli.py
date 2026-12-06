"""`papyrus` — the command line.

papyrus convert report.pdf                  # markdown to stdout
papyrus convert docs/ -o out/ --recursive   # a whole tree
papyrus convert deck.pptx --chunk -o out/   # + chunks.jsonl
papyrus inspect weird.bin                   # what is this, and why
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table as RichTable

from papyrus import __version__
from papyrus.config import ConvertOptions, Limits
from papyrus.converter import ConversionResult, Converter
from papyrus.detect import detect
from papyrus.errors import PapyrusError
from papyrus.formats import listing, plugin_formats
from papyrus.naming import sanitize_stem
from papyrus.utils.files import human_bytes

app = typer.Typer(
    name="papyrus",
    help="Universal document ingestion — any file in, agent-ready Markdown out.",
    no_args_is_help=True,
    add_completion=False,
)
# Results (Markdown, `inspect`, `formats`, the version) go to stdout;
# progress, summaries and errors to stderr.
console = Console(stderr=True)
out = Console()

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".next", "dist", "build"}


def _version_option(value: bool) -> None:
    if value:
        out.print(f"papyrus {__version__}")
        raise typer.Exit()


@app.callback()
def _main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_option,
            is_eager=True,
            help="Print the version and exit.",
        ),
    ] = False,
) -> None:
    """Universal document ingestion — any file in, agent-ready Markdown out."""


# Flags take no value; an empty metavar keeps help from printing a type
# name such as <bool> next to them (newer Typer releases do).
FLAG = ""


@app.command()
def convert(
    paths: Annotated[list[Path], typer.Argument(metavar="PATHS...", help="Files or directories to convert.")],
    output: Annotated[
        Path | None,
        typer.Option(
            "--out",
            "-o",
            metavar="PATH",
            help="Write here instead of stdout: a directory (created if needed), "
            "or a file name ending in .md when converting one file.",
        ),
    ] = None,
    recursive: Annotated[
        bool, typer.Option("--recursive", "-r", metavar=FLAG, help="Descend into directories.")
    ] = False,
    chunk: Annotated[
        bool, typer.Option("--chunk", metavar=FLAG, help="Also write heading-aware chunks.jsonl (needs -o).")
    ] = False,
    chunk_size: Annotated[
        int, typer.Option("--chunk-size", min=1, metavar="CHARS", help="Target characters per chunk.")
    ] = 1200,
    chunk_overlap: Annotated[
        int,
        typer.Option("--chunk-overlap", min=0, metavar="CHARS", help="Characters carried between chunks."),
    ] = 120,
    ir: Annotated[
        bool, typer.Option("--ir", metavar=FLAG, help="Also write the Document IR as JSON (needs -o).")
    ] = False,
    frontmatter: Annotated[
        bool, typer.Option("--frontmatter/--no-frontmatter", metavar=FLAG, help="YAML provenance header.")
    ] = True,
    images: Annotated[
        str, typer.Option("--images", metavar="MODE", help="extract | reference | placeholder | omit")
    ] = "reference",
    page_anchors: Annotated[
        bool,
        typer.Option("--page-anchors/--no-page-anchors", metavar=FLAG, help="Emit <!-- papyrus:page N -->."),
    ] = True,
    tables: Annotated[str, typer.Option("--tables", metavar="FORMAT", help="pipe | html | csv")] = "pipe",
    ocr: Annotated[
        bool, typer.Option("--ocr", metavar=FLAG, help="OCR scanned pages and images (needs Tesseract).")
    ] = False,
    hidden_sheets: Annotated[
        bool, typer.Option("--hidden-sheets", metavar=FLAG, help="Include hidden spreadsheet sheets.")
    ] = False,
    stored_values: Annotated[
        bool,
        typer.Option(
            "--stored-values",
            metavar=FLAG,
            help="Spreadsheets: stored values (0.05) instead of displayed (5%).",
        ),
    ] = False,
    max_mb: Annotated[
        int | None,
        typer.Option(
            "--max-mb",
            metavar="MB",
            help="Per-file ceiling in MB (default: PAPYRUS_MAX_FILE_BYTES, else 50).",
        ),
    ] = None,
    max_seconds: Annotated[
        int | None,
        typer.Option(
            "--max-seconds",
            min=0,
            metavar="SECONDS",
            help="Time budget per file in seconds, 0 for none (default: PAPYRUS_MAX_SECONDS, else none).",
        ),
    ] = None,
    quiet: Annotated[bool, typer.Option("--quiet", "-q", metavar=FLAG, help="Suppress the summary.")] = False,
) -> None:
    """Convert files to Markdown."""
    if images not in ("extract", "reference", "placeholder", "omit"):
        raise typer.BadParameter("--images must be extract, reference, placeholder or omit")
    if tables not in ("pipe", "html", "csv"):
        raise typer.BadParameter("--tables must be pipe, html or csv")
    if output is None and (chunk or ir):
        flags = " and ".join(f for f, on in (("--chunk", chunk), ("--ir", ir)) if on)
        _usage_error(f"{flags} write files next to the Markdown, so they need -o/--out DIR.")

    # Without --max-mb or --max-seconds a ceiling comes from the environment, like every other limit.
    limits = Limits()
    if max_mb is not None:
        limits.max_file_bytes = max_mb * 1024 * 1024
    if max_seconds is not None:
        limits.max_seconds = max_seconds
    options = ConvertOptions(
        frontmatter=frontmatter,
        page_anchors=page_anchors,
        images=images,  # type: ignore[arg-type]
        table_format=tables,  # type: ignore[arg-type]
        chunk=chunk,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        ocr=ocr,
        include_hidden_sheets=hidden_sheets,
        spreadsheet_values="stored" if stored_values else "displayed",
        limits=limits,
    )

    targets = _collect(paths, recursive)
    if not targets:
        console.print("No files to convert.", style="red", markup=False)
        raise typer.Exit(1)
    if output is None and len(targets) > 1:
        _usage_error("Multiple files need --out; stdout can only carry one document.")
    # `-o report.md` names the Markdown file itself; anything else is a directory.
    out_file = output is not None and output.suffix.lower() == ".md" and not output.is_dir()
    if out_file and len(targets) > 1:
        _usage_error(
            f"{output} names one Markdown file, but there are {len(targets)} inputs: pass a directory."
        )

    converter = Converter(options=options)
    results: list[tuple[Path, ConversionResult]] = []
    failures: list[tuple[Path, str]] = []
    used: set[str] = set()

    for path in targets:
        try:
            result = converter.convert(path)
        except PapyrusError as exc:
            failures.append((path, str(exc)))
            console.print(f"[red]✗[/red] {escape(str(path))} — {escape(str(exc))}")
            continue
        results.append((path, result))

        if output is None:
            out.file.write(result.markdown)
        else:
            if out_file:
                written = result.write(output.parent, stem=output.stem)
            else:
                written = result.write(output, stem=_stem(path, paths, used))
            if ir:
                result.write_ir(written["markdown"].with_suffix(".json"))
            if not quiet:
                console.print(f"[green]✓[/green] {escape(str(path))} → {escape(str(written['markdown']))}")

    if not quiet and (output is not None or len(results) > 1):
        _summary(results, failures)
    if failures and not results:
        raise typer.Exit(1)


@app.command()
def inspect(
    path: Annotated[Path, typer.Argument(metavar="PATH", help="File to identify and profile.")],
    show: Annotated[int, typer.Option("--show", metavar="LINES", help="Lines of Markdown to preview.")] = 20,
) -> None:
    """Identify a file and report what conversion would produce."""
    if not path.is_file():
        console.print(f"Not a file: {path}", style="red", markup=False)
        raise typer.Exit(1)

    data = path.read_bytes()
    detection = detect(path.name, data)

    facts = RichTable(show_header=False, box=None, pad_edge=False)
    facts.add_column(style="dim", no_wrap=True)
    facts.add_column(overflow="fold")  # a long path wraps rather than losing its end
    facts.add_row("file", escape(str(path)))
    facts.add_row("size", human_bytes(len(data)))
    facts.add_row("format", f"[bold]{escape(detection.format)}[/bold]")
    facts.add_row("media type", escape(detection.media_type))
    facts.add_row("detected via", f"{detection.via} (confidence {detection.confidence:.0%})")

    try:
        result = Converter().convert_bytes(data, path.name)
    except PapyrusError as exc:
        facts.add_row("conversion", f"[red]{escape(str(exc))}[/red]")
        out.print(facts)
        raise typer.Exit(1) from exc

    counts: dict[str, int] = {}
    for block in result.document.blocks:
        counts[block.type] = counts.get(block.type, 0) + 1

    facts.add_row("title", escape(result.document.title) if result.document.title else "[dim]none[/dim]")
    facts.add_row("blocks", ", ".join(f"{k} x{v}" for k, v in sorted(counts.items())) or "none")
    facts.add_row("words", f"{result.document.word_count:,}")
    facts.add_row("assets", str(len(result.document.assets)))
    facts.add_row("duration", f"{result.duration_ms} ms")
    for key, value in result.document.metadata.items():
        if not key.startswith("_"):
            facts.add_row(f"meta.{escape(key)}", escape(str(value)[:90]))
    for warning in result.warnings:
        facts.add_row("[yellow]warning[/yellow]", escape(warning))
    out.print(facts)

    if show > 0:
        out.rule("[dim]markdown preview[/dim]")
        body = result.markdown.split("---", 2)[-1].strip().splitlines()
        for line in body[:show]:
            out.print(line, markup=False, highlight=False)
        if len(body) > show:
            out.print(f"[dim]... {len(body) - show} more lines[/dim]")


@app.command()
def formats() -> None:
    """List the formats Papyrus reads, and the ones it refuses."""
    registered = Converter().supported_formats()
    table = RichTable(title=f"Papyrus {__version__} formats")
    table.add_column("format", style="bold cyan", no_wrap=True)
    table.add_column("status", no_wrap=True)
    table.add_column("extensions")
    for family in listing(registered)["families"]:
        table.add_row(escape(family["family"]), family["status_label"], " ".join(family["extensions"]))
    for fmt, label in plugin_formats(registered).items():
        table.add_row(escape(label), "Supported (plugin)", escape(fmt))
    out.print(table)


@app.command()
def serve(
    host: Annotated[
        str,
        typer.Option(
            "--host",
            metavar="HOST",
            help="Interface to listen on; 0.0.0.0 to accept connections from other machines.",
        ),
    ] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port", metavar="PORT", help="Port to listen on.")] = 8787,
    reload: Annotated[
        bool, typer.Option("--reload", metavar=FLAG, help="Restart when the source changes (development).")
    ] = False,
) -> None:
    """Run the HTTP API."""
    try:
        import uvicorn
    except ImportError as exc:
        console.print(
            "Install the API extra: uv pip install 'papyrus-engine[api]'", style="red", markup=False
        )
        raise typer.Exit(1) from exc
    # The API logs one line per request itself; uvicorn's access log would repeat it.
    uvicorn.run("papyrus.api.main:app", host=host, port=port, reload=reload, access_log=False)


@app.command()
def version() -> None:
    """Print the version."""
    out.print(f"papyrus {__version__}")


# ── helpers ──────────────────────────────────────────────────────────


def _collect(paths: list[Path], recursive: bool) -> list[Path]:
    found: list[Path] = []
    for path in paths:
        if path.is_file():
            found.append(path)
        elif path.is_dir():
            pattern = "**/*" if recursive else "*"
            for child in sorted(path.glob(pattern)):
                if child.is_file() and not any(p in SKIP_DIRS for p in child.parts):
                    found.append(child)
        else:
            console.print(f"[yellow]skipped[/yellow] {escape(str(path))} — not found")
    return found


def _usage_error(message: str) -> None:
    """Exit 2, like any other usage error, with the reason on stderr."""
    console.print(message, style="red", markup=False, highlight=False)
    raise typer.Exit(2)


def _stem(path: Path, roots: list[Path], used: set[str]) -> str:
    """Flatten a source path into a unique output stem.

    `a/b/c.pdf` becomes `a-b-c`. Because the extension is dropped, a
    directory holding `report.pdf` and `report.docx` would collide and one
    conversion would silently overwrite the other — so collisions fall back
    to including the extension, then a counter.
    """
    base = path.stem
    for root in roots:
        if root.is_dir():
            try:
                base = "-".join(path.relative_to(root).with_suffix("").parts)
                break
            except ValueError:
                continue

    base = sanitize_stem(base)
    candidate = base
    if candidate in used:
        candidate = f"{base}-{path.suffix.lstrip('.')}" if path.suffix else base
    counter = 2
    while candidate in used:
        candidate = f"{base}-{counter}"
        counter += 1
    used.add(candidate)
    return candidate


def _summary(results: list[tuple[Path, ConversionResult]], failures: list[tuple[Path, str]]) -> None:
    if not results and not failures:
        return
    words = sum(r.document.word_count for _, r in results)
    chunks = sum(len(r.chunks) for _, r in results)
    ms = sum(r.duration_ms for _, r in results)
    warnings = sum(len(r.warnings) for _, r in results)

    console.rule()
    parts = [f"[green]{len(results)} converted[/green]", f"{words:,} words"]
    if chunks:
        parts.append(f"{chunks} chunks")
    if warnings:
        parts.append(f"[yellow]{warnings} warnings[/yellow]")
    if failures:
        parts.append(f"[red]{len(failures)} failed[/red]")
    parts.append(f"{ms} ms")
    console.print("  ·  ".join(parts))


def main() -> None:
    try:
        app()
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
