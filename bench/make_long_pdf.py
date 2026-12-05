"""Build a long, digital, report-style PDF for timing and profiling.

Each page looks like a page of an annual report: an optional running
header and a page number, a section heading (topics rotate, so only the
header and page number repeat across pages), two paragraphs set with
`insert_textbox`, and an eight-row ruled table headed
"Region | Q1 | Q2 | Q3" drawn with `insert_text` and `draw_line`.

The content is deterministic, so the same page count always gives the
same bytes (apart from PDF metadata dates, which are fixed here).

    python bench/make_long_pdf.py OUT.pdf --pages 100
    python bench/make_long_pdf.py OUT.pdf --pages 12 --header "Acme Corp — Annual Report"

`build()` is also imported by `tests/make_hard_fixtures.py` (the 12-page
financial fixture) and `bench/profile_pdf.py`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

REGIONS = ["North", "South", "East", "West", "Central", "Coastal", "Highlands", "Islands"]
COLUMNS = ["Region", "Q1", "Q2", "Q3"]

# Section topics rotate so no heading or paragraph line repeats on most
# pages; only the running header and the page number are page furniture.
TOPICS = [
    "Retail banking",
    "Commercial lending",
    "Wealth management",
    "Insurance",
    "Asset finance",
    "Payments",
    "Treasury",
    "Property",
    "Infrastructure",
    "Energy services",
    "Agriculture",
    "Technology",
    "Logistics",
]


def _paragraphs(topic: str, number: int) -> list[str]:
    return [
        f"{topic} revenue grew steadily through the year, helped by new contracts in the "
        "northern territories and a recovery in demand for maintenance services. Operating costs "
        "rose more slowly than sales, so the margin widened for the third quarter in a row.",
        f"The table below sets out quarterly {topic.lower()} revenue by region, in thousands. "
        "Figures are unaudited and rounded to the nearest thousand; regional totals may not sum "
        f"exactly because of rounding. Note {number} explains the {topic.lower()} adjustments.",
    ]


def _figure(page: int, row: int, col: int) -> str:
    # Deterministic, plausible-looking numbers.
    value = 100 + (page * 37 + row * 53 + col * 29) % 900
    return f"{value:,}.{(page + row + col) % 10}"


def build(path: Path, pages: int = 100, header: str | None = None) -> None:
    """Write a `pages`-page report PDF to `path`."""
    import pymupdf

    out = pymupdf.open()
    out.set_metadata(
        {
            "title": header or "Annual Report",
            "author": "Papyrus bench",
            "creationDate": "D:20260101000000Z",
            "modDate": "D:20260101000000Z",
        }
    )
    width, height = pymupdf.paper_size("a4")
    left, right = 60, width - 60

    for number in range(1, pages + 1):
        page = out.new_page(width=width, height=height)

        if header:
            page.insert_text((left, 40), header, fontsize=8, color=(0.4, 0.4, 0.4))
        page.insert_text((width / 2 - 8, height - 30), str(number), fontsize=8, color=(0.4, 0.4, 0.4))

        topic = TOPICS[(number - 1) % len(TOPICS)]
        page.insert_text((left, 90), f"Section {number}: {topic}", fontsize=16, fontname="hebo")

        y = 110
        for text in _paragraphs(topic, number):
            box = pymupdf.Rect(left, y, right, y + 70)
            page.insert_textbox(box, text, fontsize=10, fontname="helv")
            y += 80

        # A ruled table: header + eight rows, four columns.
        top = y + 10
        row_h = 20
        col_w = (right - left) / len(COLUMNS)
        rows = [COLUMNS] + [[r] + [_figure(number, i, c) for c in range(1, 4)] for i, r in enumerate(REGIONS)]
        bottom = top + row_h * len(rows)
        for i in range(len(rows) + 1):
            page.draw_line((left, top + i * row_h), (right, top + i * row_h), width=0.6)
        for c in range(len(COLUMNS) + 1):
            x = left + c * col_w
            page.draw_line((x, top), (x, bottom), width=0.6)
        for i, row in enumerate(rows):
            font = "hebo" if i == 0 else "helv"
            for c, cell in enumerate(row):
                origin = (left + c * col_w + 5, top + i * row_h + 14)
                page.insert_text(origin, cell, fontsize=9, fontname=font)

    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path, garbage=3, deflate=True)
    out.close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("out", type=Path, help="where to write the PDF")
    parser.add_argument("--pages", type=int, default=100, help="page count (default 100)")
    parser.add_argument("--header", default=None, help="running header text on every page")
    args = parser.parse_args(argv)
    if args.pages < 1:
        parser.error("--pages must be at least 1")
    build(args.out, pages=args.pages, header=args.header)
    print(f"{args.pages} pages written to {args.out}")


if __name__ == "__main__":
    main()
