"""File names for the packages Papyrus writes.

The same rules run in the engine, the CLI and the site (`web/lib/package.ts`)
so a package is identical wherever it was made.
"""

from __future__ import annotations

from pathlib import Path

_RESERVED = {"con", "prn", "aux", "nul"} | {f"{p}{n}" for p in ("com", "lpt") for n in range(1, 10)}


def sanitize_stem(stem: str) -> str:
    """Make an already extension-free stem safe to write on any platform.

    Trailing dots and spaces, which Windows silently drops, are removed first so
    they cannot hide a name from the checks below. Empty becomes `document`; `manifest` (any case) would let
    `{stem}.json` overwrite `manifest.json`, so it becomes `manifest-document`;
    Windows device names get a trailing underscore.
    """
    stem = stem.rstrip(". ")
    if not stem:
        return "document"
    if stem.lower() == "manifest":
        return f"{stem}-document"
    if stem.lower() in _RESERVED:
        return f"{stem}_"
    return stem


def bundle_stem(filename: str) -> str:
    """The stem a package uses for `filename`: its last extension removed, then made safe."""
    return sanitize_stem(filename.rsplit(".", 1)[0] if "." in filename else filename)


def output_stem(path: Path, roots: list[Path], used: set[str]) -> str:
    """Flatten a source path into a unique output stem, for a folder of outputs.

    `a/b/c.pdf` under the root `a` becomes `b-c`. Because the extension is
    dropped, a directory holding `report.pdf` and `report.docx` would collide
    and one conversion would silently overwrite the other — so collisions
    fall back to including the extension, then a counter. `papyrus convert -o`
    and the MCP `convert_to_file` tool both name their outputs with this, so
    the same tree gives the same names.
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
