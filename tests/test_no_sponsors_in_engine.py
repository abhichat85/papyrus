"""Sponsor content lives on the website only, never in the engine, the CLI, MCP or the API."""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "papyrus"


def test_engine_source_never_mentions_sponsors() -> None:
    hits = [
        str(path.relative_to(SRC))
        for path in SRC.rglob("*")
        if path.is_file() and path.suffix in {".py", ".md", ".json", ".txt", ".toml"}
        if "sponsor" in path.read_text(encoding="utf-8", errors="ignore").lower()
    ]
    assert hits == []
