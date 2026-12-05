"""Render the README's supported-formats table from the format matrix.

`papyrus.formats.support_matrix()` is the single source for the claim.
This script rewrites the block between the `formats:start` and
`formats:end` markers in README.md, so the table cannot drift from it.

    python scripts/render_formats_table.py          # rewrite README.md
    python scripts/render_formats_table.py --check  # exit 1 if it is stale
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

START = "<!-- formats:start -->"
END = "<!-- formats:end -->"
README = Path(__file__).resolve().parent.parent / "README.md"

STATUS_LABEL = {
    "supported": "Supported",
    "local_only": "Local only, with OCR",
    "detected_only": "Detected, not converted",
    "not_supported": "Not in 1.0",
}
MAX_EXTENSIONS = 6


def _cell(text: str) -> str:
    return text.replace("|", "\\|").strip()


def _extensions(exts: list[str]) -> str:
    shown = ", ".join(f"`{e}`" for e in exts[:MAX_EXTENSIONS])
    return shown + (", and more" if len(exts) > MAX_EXTENSIONS else "")


def render_matrix_table(matrix: list[dict[str, Any]]) -> str:
    rows = ["| Format | Extensions | Status | Notes |", "| --- | --- | --- | --- |"]
    for e in matrix:
        rows.append(
            "| "
            + " | ".join(
                [
                    _cell(e["family"]),
                    _extensions(e["extensions"]),
                    STATUS_LABEL[e["status"]],
                    _cell(e["notes"]),
                ]
            )
            + " |"
        )
    return "\n".join(rows)


def between_markers(text: str) -> str:
    start = text.index(START) + len(START)
    return text[start : text.index(END)].strip("\n")


def render_readme(text: str, table: str) -> str:
    start = text.index(START) + len(START)
    return text[:start] + "\n" + table + "\n" + text[text.index(END) :]


def main(argv: list[str]) -> int:
    from papyrus.formats import support_matrix

    table = render_matrix_table(support_matrix())
    text = README.read_text(encoding="utf-8")
    if "--check" in argv:
        if between_markers(text) != table:
            print("README formats table is stale: run scripts/render_formats_table.py")
            return 1
        return 0
    README.write_text(render_readme(text, table), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
