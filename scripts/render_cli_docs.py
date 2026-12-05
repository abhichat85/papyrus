"""Render docs/cli.md from the CLI's own `--help` output.

The CLI is the single source for the flags it has. This script captures
`papyrus --help` and each subcommand's `--help` with Typer's `CliRunner`
(plain text, terminal width fixed at 100) and writes them to docs/cli.md,
so the page cannot drift from the code.

    python scripts/render_cli_docs.py          # rewrite docs/cli.md
    python scripts/render_cli_docs.py --check  # exit 1 if it is stale
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

DOC = Path(__file__).resolve().parent.parent / "docs" / "cli.md"
WIDTH = "100"

INTRO = """# CLI reference

This page is generated from `papyrus --help` and each subcommand's `--help`
by `scripts/render_cli_docs.py`; CI fails if it is out of date. For task-led
examples, start with the [quickstart](quickstart.md).

Output names follow the input: `papyrus convert report.pdf -o out/` writes
`out/report.md`. A second file with the same stem is written as
`report-pdf.md`, then `report-2.md`.
"""


def _help(args: list[str]) -> str:
    # Set before Typer and Rich are imported: both read these at import time.
    os.environ.update(TERMINAL_WIDTH=WIDTH, COLUMNS=WIDTH, NO_COLOR="1", TERM="dumb")
    from typer.testing import CliRunner

    from papyrus.cli import app

    result = CliRunner().invoke(app, [*args, "--help"], terminal_width=int(WIDTH))
    lines = [line.rstrip() for line in result.output.splitlines()]
    return "\n".join(lines).strip("\n")


def render() -> str:
    os.environ.update(TERMINAL_WIDTH=WIDTH, COLUMNS=WIDTH, NO_COLOR="1", TERM="dumb")
    from typer.main import get_command

    from papyrus.cli import app

    parts = [INTRO, "## papyrus\n\n```text\n" + _help([]) + "\n```\n"]
    for name in sorted(get_command(app).commands):  # type: ignore[attr-defined]
        parts.append(f"## papyrus {name}\n\n```text\n{_help([name])}\n```\n")
    return "\n".join(parts)


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        if not DOC.exists() or DOC.read_text(encoding="utf-8") != text:
            print("docs/cli.md is stale: run scripts/render_cli_docs.py")
            return 1
        return 0
    DOC.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
