"""Framework integrations, shipped as extras.

Nothing here is imported by `import papyrus`. Each submodule imports its
framework on load and says which extra to install when it is missing.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal

from papyrus import ConvertOptions, convert

Mode = Literal["chunks", "document"]


def records(path: str | Path, chunk_size: int, mode: Mode) -> Iterator[tuple[str, dict[str, Any]]]:
    """Convert `path` and yield (text, flat metadata) pairs, one per chunk or one in all."""
    result = convert(path, ConvertOptions(chunk=True, chunk_size=chunk_size))
    base = {
        "source": str(path),
        "format": result.detection.format,
        "sha256": result.document.source.sha256,
    }
    if mode == "document":
        yield result.markdown, {**base, "title": result.document.title}
        return
    for chunk in result.chunks:
        yield (
            chunk.text,
            {
                **base,
                "chunk_index": chunk.index,
                "heading_path": " > ".join(chunk.heading_path),
                "page": chunk.pages[0] if chunk.pages else None,
            },
        )
