"""File names for the packages Papyrus writes.

The same rules run in the engine, the CLI and the site (`web/lib/package.ts`)
so a package is identical wherever it was made.
"""

from __future__ import annotations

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
