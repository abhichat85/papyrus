"""Start `papyrus-mcp` over stdio and check it offers exactly the five tools.

    python examples/mcp_check.py

Needs Papyrus installed (`pip install "papyrus-engine @
git+https://github.com/abhichat85/papyrus"`; once it is on PyPI,
`pip install papyrus-engine`). The MCP SDK is a core dependency. Prints one tool
name per line and exits non-zero if the set is not what the docs promise.
"""

from __future__ import annotations

import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

EXPECTED = {
    "inspect_document",
    "convert_document",
    "convert_to_file",
    "convert_to_chunks",
    "list_supported_formats",
}


async def tool_names() -> list[str]:
    # The same server `papyrus-mcp` starts, run by module so it needs no PATH entry.
    server = StdioServerParameters(
        command=sys.executable, args=["-m", "papyrus.mcp.server"], env=dict(os.environ)
    )
    async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        return sorted(tool.name for tool in (await session.list_tools()).tools)


def main() -> int:
    names = asyncio.run(tool_names())
    for name in names:
        print(name)
    if set(names) != EXPECTED or len(names) != len(EXPECTED):
        print(f"expected exactly {sorted(EXPECTED)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
