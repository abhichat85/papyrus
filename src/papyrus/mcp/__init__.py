"""MCP server — gives any MCP-capable agent eyes on any file format."""

from __future__ import annotations

from typing import Any

__all__ = ["build_server", "main"]


def __getattr__(name: str) -> Any:
    # Imported on first use, not here: `python -m papyrus.mcp.server` would
    # otherwise find the module already imported (by this package) before it
    # runs, and Python warns about exactly that.
    if name in __all__:
        from papyrus.mcp import server

        return getattr(server, name)
    raise AttributeError(f"module 'papyrus.mcp' has no attribute {name!r}")
