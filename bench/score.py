"""Score each tool's Markdown against ground truth taken from the source files.

    python bench/score.py <corpus-dir> <out-dir> [report.md]

Reads <out-dir>/<tool>/results.json and the Markdown written by
convert_all.py for every tool present, and writes <out-dir>/scores.json plus
a Markdown report.

Ground truth never comes from any tool under test:
- Word: heading styles, table cells and body text, via python-docx.
- PowerPoint: slide titles, table cells and every text frame, via python-pptx.
- Excel: every non-empty cell, via openpyxl (cached values).
- HTML: h1–h6, <table> cells and visible text, via BeautifulSoup.
- Notebooks / CSV: the cells themselves.
- PDF: text from `pdftotext` (Poppler, which none of the tools use) and
  headings from the PDF's own outline (bookmarks), where it has one.
  PDF tables have no automatic truth and are reported as counts only.

Metrics, each in 0..1, averaged over the documents where truth exists:
- text recall: share of the reference's words present in the output
  (multiset overlap of lowercase alphanumeric tokens);
- heading recall: share of true headings that appear as Markdown headings;
- table cell recall: share of non-empty true cells that appear inside a
  Markdown table in the output.
Generated fuzzer files (deliberately corrupt) are scored for robustness only.
"""

from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

TOKEN = re.compile(r"[a-z0-9]+")
FAMILY = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".pptx": "pptx",
    ".xlsx": "xlsx",
    ".html": "html",
    ".htm": "html",
    ".ipynb": "other",
    ".csv": "other",
    ".epub": "other",
}
MAX_TRUTH_TOKENS = 200_000
MAX_TRUTH_CELLS = 3_000


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


def norm(text: str) -> str:
    return " ".join(tokens(text))


# ── ground truth ─────────────────────────────────────────────────────


def truth_for(path: Path) -> dict:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _pdf(path)
    if suffix == ".docx":
        return _docx(path)
    if suffix == ".pptx":
        return _pptx(path)
    if suffix == ".xlsx":
        return _xlsx(path)
    if suffix in (".html", ".htm"):
        return _html(path)
    if suffix == ".ipynb":
        return _ipynb(path)
    if suffix == ".csv":
        return _csv(path)
    return {}


def _pdf(path: Path) -> dict:
    text = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", str(path), "-"], capture_output=True, text=True, timeout=120
    ).stdout
    headings = None
    try:
        import pymupdf  # only to read the outline metadata, not to extract content

        with pymupdf.open(path) as pdf:
            toc = [title for _, title, _ in pdf.get_toc() if title.strip()]
        headings = toc or None
    except Exception:
        pass
    return {"text": text, "headings": headings, "cells": None}


def _docx(path: Path) -> dict:
    import docx

    document = docx.Document(str(path))
    headings, parts = [], []
    for paragraph in document.paragraphs:
        parts.append(paragraph.text)
        style = (paragraph.style.name if paragraph.style is not None else "") or ""
        if (style.startswith("Heading") or style == "Title") and paragraph.text.strip():
            headings.append(paragraph.text)
    cells = []
    seen: set[int] = set()
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                # python-docx repeats a merged cell once per grid column it
                # spans; the document says it once.
                if id(cell._tc) in seen:
                    continue
                seen.add(id(cell._tc))
                parts.append(cell.text)
                if cell.text.strip():
                    cells.append(cell.text)
    return {"text": "\n".join(parts), "headings": headings or None, "cells": _dedupe(cells) or None}


def _pptx(path: Path) -> dict:
    from pptx import Presentation

    deck = Presentation(str(path))
    headings, parts, cells = [], [], []

    def walk(shapes):
        for shape in shapes:
            if getattr(shape, "shape_type", None) == 6 and hasattr(shape, "shapes"):  # group
                walk(shape.shapes)
                continue
            if getattr(shape, "has_text_frame", False) and shape.text_frame.text.strip():
                parts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    for cell in row.cells:
                        parts.append(cell.text)
                        if cell.text.strip():
                            cells.append(cell.text)

    for slide in deck.slides:
        title = slide.shapes.title
        if title is not None and title.has_text_frame and title.text_frame.text.strip():
            headings.append(title.text_frame.text)
        walk(slide.shapes)
    return {"text": "\n".join(parts), "headings": headings or None, "cells": _dedupe(cells) or None}


def _xlsx(path: Path) -> dict:
    import openpyxl

    book = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    cells: list = []
    for sheet in book.worksheets:
        if not hasattr(sheet, "iter_rows"):
            continue
        for row in sheet.iter_rows(values_only=True):
            cells.extend(v for v in row if v is not None and str(v).strip())
            if len(cells) > MAX_TRUTH_CELLS:
                break
    book.close()
    text = "\n".join(str(c) for c in cells)
    return {"text": text, "headings": None, "cells": cells[:MAX_TRUTH_CELLS] or None}


def _html(path: Path) -> dict:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(path.read_bytes(), "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    headings = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])]
    cells = [c.get_text(" ", strip=True) for c in soup.find_all(["td", "th"])]
    body = soup.body or soup
    return {
        "text": body.get_text(" "),
        "headings": [h for h in headings if h] or None,
        "cells": _dedupe([c for c in cells if c])[:MAX_TRUTH_CELLS] or None,
    }


def _ipynb(path: Path) -> dict:
    notebook = json.loads(path.read_text())
    parts, headings = [], []
    for cell in notebook.get("cells", []):
        source = "".join(cell.get("source", []))
        parts.append(source)
        if cell.get("cell_type") == "markdown":
            headings += [m.group(1) for m in re.finditer(r"^#{1,6}\s+(.+)$", source, re.M)]
    return {"text": "\n".join(parts), "headings": headings or None, "cells": None}


def _csv(path: Path) -> dict:
    import csv

    with path.open(newline="", encoding="utf-8", errors="replace") as handle:
        rows = list(csv.reader(handle))
    cells = [c for row in rows for c in row if c.strip()]
    return {"text": "\n".join(cells), "headings": None, "cells": cells[:MAX_TRUTH_CELLS] or None}


def _dedupe(items: list) -> list:
    seen, out = set(), []
    for item in items:
        key = norm(str(item))
        if key and key not in seen:
            seen.add(key)
            out.append(item)
    return out


# ── reading a tool's output ──────────────────────────────────────────


def clean_markdown(markdown: str) -> str:
    """Drop what is metadata, not content, so no tool is credited for it."""
    if markdown.startswith("---\n"):
        end = markdown.find("\n---", 4)
        if end != -1:
            markdown = markdown[end + 4 :]
    return re.sub(r"<!--.*?-->", " ", markdown, flags=re.S)


def output_headings(markdown: str) -> list[str]:
    return [m.group(1) for m in re.finditer(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", markdown, re.M)]


def output_table_text(markdown: str) -> tuple[str, int]:
    """All text inside Markdown or HTML tables, and how many tables."""
    lines = markdown.splitlines()
    chunks, count, inside = [], 0, False
    for line in lines:
        is_row = line.lstrip().startswith("|")
        if is_row and not inside:
            count += 1
        inside = is_row
        if is_row:
            chunks.append(line)
    # A line break inside a cell is markup, not content.
    chunks = [re.sub(r"<br\s*/?>", " ", c, flags=re.I) for c in chunks]
    html_tables = re.findall(r"<table.*?</table>", markdown, flags=re.S | re.I)
    count += len(html_tables)
    chunks += [re.sub(r"<[^>]+>", " | ", t) for t in html_tables]
    return "\n".join(chunks), count


# ── metrics ──────────────────────────────────────────────────────────


def text_recall(reference: str, output: str) -> float | None:
    ref = Counter(tokens(reference)[:MAX_TRUTH_TOKENS])
    if not ref:
        return None
    got = Counter(tokens(output))
    return sum(min(n, got[t]) for t, n in ref.items()) / sum(ref.values())


def heading_recall(truth: list[str], output: str) -> float | None:
    if not truth:
        return None
    found = [norm(h) for h in output_headings(output)]
    hits = 0
    for heading in truth:
        want = norm(heading)
        if want and any(
            want == f or (len(want) > 3 and (want in f or (len(f) > 3 and f in want))) for f in found
        ):
            hits += 1
    return hits / len(truth)


def _numeric_forms(value) -> list[str]:
    if isinstance(value, bool):
        return [str(value).lower()]
    if isinstance(value, (int, float)):
        forms = {f"{value:g}", str(value), f"{round(value, 2):g}", f"{round(value):d}"}
        if 0 < abs(value) < 1:
            forms |= {f"{value * 100:g}", f"{round(value * 100, 1):g}", f"{round(value * 100):d}"}
        return [norm(f) for f in forms]
    return [norm(str(value))]


def cell_recall(cells: list, output: str) -> float | None:
    if not cells:
        return None
    table_text, _ = output_table_text(output)
    haystack = " " + norm(table_text.replace(",", "")) + " "
    hits = 0
    for cell in cells:
        forms = _numeric_forms(cell) if not isinstance(cell, str) else [norm(cell.replace(",", ""))]
        if any(f and f" {f} " in haystack for f in forms):
            hits += 1
    return hits / len(cells)


# ── report ───────────────────────────────────────────────────────────


def main() -> int:
    if len(sys.argv) not in (3, 4):
        print(__doc__)
        return 2
    corpus, out = Path(sys.argv[1]), Path(sys.argv[2])
    report_path = Path(sys.argv[3]) if len(sys.argv) == 4 else out / "report.md"

    runs = {}
    for results in sorted(out.glob("*/results.json")):
        data = json.loads(results.read_text())
        runs[data["tool"]] = data
    tools = [t for t in ("papyrus", "markitdown", "docling") if t in runs] + sorted(
        t for t in runs if t not in ("papyrus", "markitdown", "docling")
    )

    documents = []
    for path in sorted(p for p in corpus.iterdir() if p.is_file()):
        fuzz = "clusterfuzz" in path.name
        truth = {} if fuzz else truth_for(path)
        row = {
            "name": path.name,
            "family": FAMILY.get(path.suffix.lower(), "other"),
            "fuzz": fuzz,
            "tools": {},
        }
        for tool in tools:
            record = next((r for r in runs[tool]["files"] if r["name"] == path.name), None)
            md_path = out / tool / f"{path.name}.md"
            markdown = (
                clean_markdown(md_path.read_text()) if record and record["ok"] and md_path.exists() else ""
            )
            entry = {
                "ok": bool(record and record["ok"]),
                "seconds": record and record["seconds"],
                "error": record and record["error"],
            }
            if not fuzz and entry["ok"]:
                entry["text_recall"] = text_recall(truth.get("text", ""), markdown)
                entry["heading_recall"] = heading_recall(truth.get("headings") or [], markdown)
                entry["cell_recall"] = cell_recall(truth.get("cells") or [], markdown)
                entry["tables_found"] = output_table_text(markdown)[1]
            row["tools"][tool] = entry
        documents.append(row)

    (out / "scores.json").write_text(
        json.dumps({"tools": {t: runs[t]["version"] for t in tools}, "documents": documents}, indent=2)
    )
    report_path.write_text(render(tools, runs, documents))
    print(report_path)
    return 0


def _mean(values) -> str:
    values = [v for v in values if v is not None]
    return f"{statistics.mean(values) * 100:.0f}%" if values else "—"


def render(tools: list[str], runs: dict, documents: list[dict]) -> str:
    real = [d for d in documents if not d["fuzz"]]
    lines = [
        "| | " + " | ".join(f"{t} {runs[t]['version']}" for t in tools) + " |",
        "|---|" + "---:|" * len(tools),
    ]

    def row(label, fn):
        lines.append(f"| {label} | " + " | ".join(fn(t) for t in tools) + " |")

    row(f"converted (of {len(real)} real documents)", lambda t: str(sum(d["tools"][t]["ok"] for d in real)))
    row("text recall", lambda t: _mean(d["tools"][t].get("text_recall") for d in real if d["tools"][t]["ok"]))
    row(
        "heading recall",
        lambda t: _mean(d["tools"][t].get("heading_recall") for d in real if d["tools"][t]["ok"]),
    )
    row(
        "table cell recall",
        lambda t: _mean(d["tools"][t].get("cell_recall") for d in real if d["tools"][t]["ok"]),
    )
    row(
        "median seconds",
        lambda t: (
            f"{statistics.median([d['tools'][t]['seconds'] for d in real if d['tools'][t]['ok']]):.2f}"
            if any(d["tools"][t]["ok"] for d in real)
            else "—"
        ),
    )
    summary = "\n".join(lines)

    fam_lines = []
    for family in ("pdf", "docx", "pptx", "xlsx", "html", "other"):
        docs = [d for d in real if d["family"] == family]
        if not docs:
            continue
        fam_lines.append(f"\n**{family}** ({len(docs)} documents)\n")
        fam_lines.append("| | " + " | ".join(tools) + " |")
        fam_lines.append("|---|" + "---:|" * len(tools))
        for label, key in (
            ("text recall", "text_recall"),
            ("heading recall", "heading_recall"),
            ("table cell recall", "cell_recall"),
        ):
            fam_lines.append(
                f"| {label} | "
                + " | ".join(
                    _mean(d["tools"][t].get(key) for d in docs if d["tools"][t]["ok"]) for t in tools
                )
                + " |"
            )
        fam_lines.append(
            "| converted | "
            + " | ".join(f"{sum(d['tools'][t]['ok'] for d in docs)}/{len(docs)}" for t in tools)
            + " |"
        )

    per_doc = ["| document | " + " | ".join(tools) + " |", "|---|" + "---|" * len(tools)]
    for d in documents:
        cells = []
        for t in tools:
            e = d["tools"][t]
            if not e["ok"]:
                cells.append(f"✗ {(e['error'] or '')[:40]}")
            elif d["fuzz"]:
                cells.append("✓ (corrupt input)")
            else:
                parts = [f"text {e['text_recall'] * 100:.0f}%" if e.get("text_recall") is not None else None]
                if e.get("heading_recall") is not None:
                    parts.append(f"h {e['heading_recall'] * 100:.0f}%")
                if e.get("cell_recall") is not None:
                    parts.append(f"cells {e['cell_recall'] * 100:.0f}%")
                parts.append(f"{e['tables_found']} tbl")
                parts.append(f"{e['seconds']:.1f}s")
                cells.append(" · ".join(p for p in parts if p))
        per_doc.append(f"| {d['name'][:48]} | " + " | ".join(cells) + " |")

    return (
        "# Benchmark results\n\n"
        + summary
        + "\n\n## By format\n"
        + "\n".join(fam_lines)
        + "\n\n## Every document\n\n"
        + "\n".join(per_doc)
        + "\n"
    )


if __name__ == "__main__":
    raise SystemExit(main())
