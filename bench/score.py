"""Score each tool's Markdown against ground truth taken from the source files.

    python bench/score.py <corpus-dir> <out-dir> [RESULTS.md]
        [--json results.json] [--details report.md] [--expect tool,tool,...]

Reads every <out-dir>/*/results.json written by convert_all.py (one folder
per tool, whatever the folder is called) and the Markdown next to it, and
writes the report (RESULTS.md: summary, per-format tables, seconds per
page, every failure and timeout, versions, runner, method), the results as
JSON, and optionally the per-document table as a separate file. A tool in
--expect without a results.json still gets a column, marked "no results".

GitHub gives every job its own machine, so the tools' absolute times come
from different CPUs. Each tool's job therefore also runs Papyrus after the
tool, on the same machine, into <tool folder>/papyrus-reference/papyrus/
(a results.json and Markdown like any run). Where that reference exists,
the report adds the tool's speed against Papyrus on the same machine: the
ratio of the two median times over the documents both converted. A run
without references (an older one) is scored exactly as before.

Ground truth never comes from any tool under test:
- Word: heading styles, table cells and body text, via python-docx.
- PowerPoint: slide titles, table cells and every text frame, via python-pptx.
- Excel: every non-empty cell, via openpyxl (cached values).
- HTML: h1–h6, <table> cells and visible text, via BeautifulSoup.
- Notebooks / CSV: the cells themselves.
- PDF: text from `pdftotext` (Poppler, which none of the tools use) and
  headings from the PDF's own outline (bookmarks), where it has one.
  PDF tables have no automatic truth and are reported as counts only.
- Scanned PDF (marked "scanned" in corpus.json): no text layer, so no
  automatic truth; a passage transcribed by hand, kept in corpus.json.

Metrics, each in 0..1, averaged over the documents where truth exists:
- text recall: share of the reference's words present in the output
  (multiset overlap of lowercase alphanumeric tokens);
- heading recall: share of true headings that appear as Markdown headings;
- table cell recall: share of non-empty true cells that appear inside a
  Markdown table in the output.
Generated fuzzer files (deliberately corrupt) are scored for robustness only.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import statistics
import subprocess
from collections import Counter
from pathlib import Path

MANIFEST = Path(__file__).with_name("corpus.json")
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
    # python-docx repeats a merged cell once per grid column it spans; the
    # document says it once. Keyed by id() with the element kept alive, so a
    # freed proxy's id is never reused for a different cell.
    seen: dict[int, object] = {}
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                if id(cell._tc) in seen:
                    continue
                seen[id(cell._tc)] = cell._tc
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


# ── the tools ────────────────────────────────────────────────────────

#: Report order. A tool expected but without results still gets a column.
ORDER = ("papyrus", "markitdown", "docling", "marker-fast", "marker-balanced", "mineru")
NAMES = {
    "papyrus": "Papyrus",
    "markitdown": "MarkItDown",
    "docling": "Docling",
    "marker-fast": "Marker",
    "marker-balanced": "Marker",
    "mineru": "MinerU",
}
DEFAULT_MODES = {"marker-fast": "fast", "marker-balanced": "balanced", "mineru": "basic"}
HOW = {
    "papyrus": "default options (OCR is opt-in, so off)",
    "markitdown": "`markitdown[all]`, default options",
    "docling": "default pipeline, on CPU",
    "marker-fast": "`mode=fast`: in-process layout and OCR models (ONNX), no vision-language model",
    "marker-balanced": (
        "`mode=balanced`: the same, plus Marker's local Surya vision-language model for tables, "
        "equations and scanned pages, served by llama.cpp on the runner's CPU"
    ),
    "mineru": "`tier=basic`: small layout, OCR, formula and table models (ONNX on CPU), no VLM",
}
FAMILIES = (
    ("pdf", "**PDF**"),
    ("scanned", "**Scanned PDF**"),
    ("docx", "**Word**"),
    ("pptx", "**PowerPoint**"),
    ("xlsx", "**Excel**"),
    ("html", "**HTML**"),
    ("other", "**Other**"),
)


def load_manifest(path: Path | None = None) -> dict:
    return json.loads((path or MANIFEST).read_text())


def pdf_pages(path: Path) -> int | None:
    try:
        import pymupdf

        with pymupdf.open(path) as pdf:
            return pdf.page_count
    except Exception:
        return None


SAME_MACHINE_ROW = "median time vs Papyrus, same machine (Papyrus = 1×)"
#: Where a tool's job leaves the Papyrus run it made on the same machine, inside the tool's folder.
REFERENCE = Path("papyrus-reference") / "papyrus"

REQUIREMENTS = Path(__file__).with_name("requirements")
DISTRIBUTIONS = {"marker-fast": "marker-pdf", "marker-balanced": "marker-pdf"}


def pinned_version(tool: str) -> str | None:
    """The version bench/requirements/ pins for a tool, for a tool whose job left no results."""
    name = DISTRIBUTIONS.get(tool, tool)
    path = REQUIREMENTS / f"{name.split('-')[0]}.txt"
    if not path.exists():
        return None
    match = re.search(rf"^{re.escape(name)}(?:\[[^\]]*\])?==(\S+)", path.read_text(), re.M)
    return match.group(1) if match else None


def _label(tool: str, info: dict) -> str:
    parts = [NAMES.get(tool, tool), info.get("version") or "", info.get("mode") or ""]
    return " ".join(p for p in parts if p)


# ── scoring every document ───────────────────────────────────────────


def build(
    corpus: Path,
    out: Path,
    expect: list[str] | tuple[str, ...] = ORDER,
    manifest: dict | None = None,
    details_link: str | None = None,
    json_link: str | None = None,
) -> tuple[str, dict]:
    """Score every tool's output under `out` against `corpus`; return (RESULTS.md, results)."""
    manifest = manifest if manifest is not None else load_manifest()
    listed = {d["name"]: d for d in manifest.get("documents", [])}

    runs: dict[str, dict] = {}
    folders: dict[str, Path] = {}
    for results in sorted(out.glob("*/results.json")):
        data = json.loads(results.read_text())
        runs[data["tool"]] = data
        folders[data["tool"]] = results.parent
    tools = [t for t in ORDER if t in runs or t in expect]
    tools += sorted(t for t in set(runs) | set(expect) if t not in tools)

    info: dict[str, dict] = {}
    for tool in tools:
        run = runs.get(tool)
        if run is None:
            info[tool] = {"status": "no results", "version": None, "mode": DEFAULT_MODES.get(tool)}
        else:
            info[tool] = {
                "status": "ok" if run.get("complete", True) else "incomplete",
                "version": run.get("version"),
                "mode": run.get("mode") or DEFAULT_MODES.get(tool),
                "runner": run.get("runner"),
                "commit": run.get("commit"),
                "time_limit_s": run.get("time_limit_s"),
                "load_error": run.get("load_error"),
                "load_error_where": run.get("load_error_where"),
                "load_error_harness": bool(run.get("load_error_harness")),
            }
        info[tool]["label"] = _label(tool, info[tool])
        reference = read_reference(folders[tool]) if tool in folders and tool != "papyrus" else None
        if reference is not None:
            info[tool]["reference"] = reference

    present = sorted(p for p in corpus.iterdir() if p.is_file())
    documents = []
    for path in present:
        spec = listed.get(path.name, {})
        scanned = bool(spec.get("scanned"))
        fuzz = "clusterfuzz" in path.name
        if fuzz:
            truth = {}
        elif scanned:
            truth = {"text": spec.get("truth", ""), "headings": None, "cells": None}
        else:
            truth = truth_for(path)
        family = "scanned" if scanned else FAMILY.get(path.suffix.lower(), "other")
        row = {
            "name": path.name,
            "family": family,
            "fuzz": fuzz,
            "pages": pdf_pages(path) if path.suffix.lower() == ".pdf" else None,
            "tools": {},
        }
        for tool in tools:
            row["tools"][tool] = _entry(tool, runs.get(tool), folders.get(tool), path, truth, fuzz)
        documents.append(row)

    for tool in tools:
        if "reference" in info[tool]:
            info[tool]["reference"]["against_papyrus"] = against_papyrus(
                tool, documents, info[tool]["reference"]
            )

    data = {
        "generated": datetime.date.today().isoformat(),
        "tools": info,
        "documents": documents,
        "missing": sorted(set(listed) - {p.name for p in present}),
        "scanned_truth_words": {
            name: len(tokens(spec.get("truth", ""))) for name, spec in listed.items() if spec.get("scanned")
        },
    }
    return render(data, details_link, json_link), data


def _entry(tool: str, run: dict | None, folder: Path | None, path: Path, truth: dict, fuzz: bool) -> dict:
    if run is None:
        return {"status": "no results", "ok": False, "seconds": None, "error": "no results for this tool"}
    record = next((r for r in run["files"] if r["name"] == path.name), None)
    if record is None and not run.get("complete", True) and run.get("in_progress") == path.name:
        # The whole job was killed while this file was converting: the file it hung on.
        error = "timeout: the job was killed while converting this file"
        return {"status": "timeout", "ok": False, "seconds": None, "error": error}
    if record is None:
        error = (
            "not run: the run ended before this file"
            if not run.get("complete", True)
            else "not in this tool's run"
        )
        return {"status": "not run", "ok": False, "seconds": None, "error": error}
    status = record.get("status") or ("ok" if record["ok"] else "error")
    if status == "error" and (record.get("error") or "").startswith("timeout"):
        status = "timeout"  # results.json from before statuses were recorded
    entry = {
        "status": status,
        "ok": bool(record["ok"]),
        "seconds": record["seconds"],
        "error": record["error"],
        "where": record.get("where"),
        "harness": bool(record.get("harness")),
        "trace": record.get("trace"),
    }
    if entry["ok"] and not fuzz:
        md_path = folder / f"{path.name}.md"
        markdown = clean_markdown(md_path.read_text()) if md_path.exists() else ""
        entry["text_recall"] = text_recall(truth.get("text", ""), markdown)
        entry["heading_recall"] = heading_recall(truth.get("headings") or [], markdown)
        entry["cell_recall"] = cell_recall(truth.get("cells") or [], markdown)
        entry["tables_found"] = output_table_text(markdown)[1]
    return entry


def read_reference(folder: Path) -> dict | None:
    """The Papyrus run a tool's job made on the same machine, after the tool; None without one.

    Only what the comparison needs is kept: each converted document's seconds, and the machine.
    A missing or unreadable results.json is no reference (the step failed, or the run predates it).
    """
    path = folder / REFERENCE / "results.json"
    try:
        run = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(run, dict) or run.get("tool") != "papyrus" or not isinstance(run.get("files"), list):
        return None
    seconds = {
        r["name"]: r["seconds"]
        for r in run["files"]
        if isinstance(r, dict) and r.get("ok") and isinstance(r.get("seconds"), (int, float)) and "name" in r
    }
    return {
        "version": run.get("version"),
        "commit": run.get("commit"),
        "runner": run.get("runner"),
        "complete": run.get("complete", True),
        "load_error": run.get("load_error"),
        "seconds": seconds,
    }


def against_papyrus(tool: str, documents: list[dict], reference: dict) -> dict:
    """The tool's speed against its same-machine Papyrus reference, on matched documents only.

    Matched: the real (not fuzzer) documents both the tool and the reference converted. The
    headline is the ratio of median times (the tool's median over Papyrus's median), the
    same-machine counterpart of the "median seconds per document" row; the median of the
    per-document ratios is kept beside it.
    """
    pairs = []
    for d in documents:
        entry = d["tools"].get(tool) or {}
        ref = reference["seconds"].get(d["name"])
        if d["fuzz"] or not entry.get("ok") or entry.get("seconds") is None or ref is None:
            continue
        pairs.append((entry["seconds"], ref))
    result = {
        "documents": len(pairs),
        "tool_median_s": None,
        "papyrus_median_s": None,
        "ratio_of_medians": None,
        "median_of_ratios": None,
    }
    if not pairs:
        return result
    tool_median = statistics.median(t for t, _ in pairs)
    ref_median = statistics.median(r for _, r in pairs)
    ratios = [t / r for t, r in pairs if r > 0]
    result.update(
        tool_median_s=tool_median,
        papyrus_median_s=ref_median,
        ratio_of_medians=tool_median / ref_median if ref_median > 0 else None,
        median_of_ratios=statistics.median(ratios) if ratios else None,
    )
    return result


# ── the report ───────────────────────────────────────────────────────


def _pct(values) -> float | None:
    values = [v for v in values if v is not None]
    return statistics.mean(values) * 100 if values else None


def _fmt_pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.0f}%"


def _seconds(total: float) -> str:
    return f"{total:.1f}" if total < 100 else f"{total:.0f}"


def _cell_text(text: str) -> str:
    return text.replace("|", "/").replace("`", "'").replace("\n", " ")


def _bold_best(cells: list[str], values: list[float | None], higher: bool = True) -> list[str]:
    known = [v for v in values if v is not None]
    if len(known) < 2:
        return cells
    best = max(known) if higher else min(known)
    return [
        f"**{c}**" if v is not None and round(v, 6) == round(best, 6) else c
        for c, v in zip(cells, values, strict=True)
    ]


def render(data: dict, details_link: str | None = None, json_link: str | None = None) -> str:
    tools = list(data["tools"])
    info = data["tools"]
    docs = data["documents"]
    real = [d for d in docs if not d["fuzz"]]
    pdfs = [d for d in real if d["family"] == "pdf"]
    scanned = [d for d in real if d["family"] == "scanned"]
    refs = _has_references(info)
    timed = [
        t
        for t in tools
        if t != "papyrus" and any(d["tools"][t]["ok"] and d["tools"][t]["seconds"] is not None for d in real)
    ]
    lines: list[str] = []

    def table_row(label: str, cells: list[str]) -> None:
        lines.append(f"| {label} | " + " | ".join(cells) + " |")

    def entries(tool: str, subset: list[dict]) -> list[dict]:
        return [d["tools"][tool] for d in subset]

    def accepted(tool: str, subset: list[dict]) -> list[dict]:
        return [d for d in subset if d["tools"][tool]["status"] != "n/a"]

    def converted(tool: str, subset: list[dict]) -> list[dict]:
        return [d for d in subset if d["tools"][tool]["ok"]]

    # Title and setup.
    head = [
        "# Papyrus vs MarkItDown, Docling, Marker and MinerU",
        "",
        f"{len(real)} real public documents ({len(pdfs)} digital PDF{'s' if len(pdfs) != 1 else ''}, "
        f"{len(scanned)} scanned PDF{'s' if len(scanned) != 1 else ''}, "
        "and Word, PowerPoint, Excel, HTML and other files), scored "
        "against ground truth taken from the source files themselves — never from any tool's output. "
        f"Run {data['generated']} on GitHub Actions `ubuntu-latest`, CPU only, every tool in its own job "
        "and its own virtual environment"
        + (
            " on the same runner type."
            if len(_cpu_models(info)) <= 1
            else "; GitHub assigned each job its own machine, and the CPUs differed (below)."
        )
        + (
            " Each tool's job also ran Papyrus after the tool, on the same machine, so speed against "
            "Papyrus is also measured without a difference in CPU (below)."
            if refs
            else ""
        ),
        "",
        _runner_line(info),
        "",
    ]
    lines += head
    harness = _harness_failures(tools, info, real)
    if harness:
        lines += [
            f"**WARNING: {harness} failure{'s were' if harness != 1 else ' was'} raised in "
            "bench/convert_all.py (our benchmark runner), not in the tool; see Failures.**",
            "",
        ]

    # Summary.
    lines.append("| | " + " | ".join(info[t]["label"] for t in tools) + " |")
    lines.append("|---|" + "---:|" * len(tools))

    def converted_cell(tool: str) -> str:
        if info[tool]["status"] == "no results":
            return "0"
        took = accepted(tool, real)
        done = len(converted(tool, real))
        return str(done) if len(took) == len(real) else f"{done} of {len(took)} accepted"

    table_row(f"converted (of {len(real)} real documents)", [converted_cell(t) for t in tools])
    scored = [d for d in real if d["family"] != "scanned"]

    def complete(tool: str, subset: list[dict]) -> bool:
        """Converted every document in `subset` that it accepts: only those compete for bold."""
        return all(e["ok"] for e in entries(tool, subset) if e["status"] != "n/a")

    def contenders(values: list, subset: list[dict]) -> list:
        return [v if complete(t, subset) else None for t, v in zip(tools, values, strict=True)]

    for label, key in (
        ("text recall", "text_recall"),
        ("heading recall", "heading_recall"),
        ("table cell recall", "cell_recall"),
    ):
        values = [_pct(e.get(key) for e in entries(t, scored) if e["ok"]) for t in tools]
        cells = _bold_best([_fmt_pct(v) for v in values], contenders(values, scored))
        table_row(label, cells)

    medians = []
    for t in tools:
        secs = [e["seconds"] for e in entries(t, real) if e["ok"] and e["seconds"] is not None]
        medians.append(statistics.median(secs) if secs else None)
    table_row(
        "median seconds per document",
        _bold_best(
            ["—" if m is None else f"{m:.2f}" for m in medians], contenders(medians, real), higher=False
        ),
    )
    if refs:
        table_row(SAME_MACHINE_ROW, [_vs_papyrus_cell(t, info) for t in tools])

    totals, cells = [], []
    for t in tools:
        done = converted(t, pdfs)
        if pdfs and len(done) == len(pdfs):
            total = sum(d["tools"][t]["seconds"] or 0 for d in done)
            totals.append(total)
            cells.append(_seconds(total))
        else:
            totals.append(None)
            cells.append(f"— ({len(done)} of {len(pdfs)} converted)" if pdfs else "—")
    table_row(f"seconds for all {len(pdfs)} PDFs", _bold_best(cells, totals, higher=False))

    rates, cells = [], []
    for t in tools:
        done = [d for d in converted(t, pdfs) if d["pages"]]
        pages = sum(d["pages"] for d in done)
        if not pages:
            rates.append(None)
            cells.append("—")
            continue
        rate = sum(d["tools"][t]["seconds"] or 0 for d in done) / pages
        rates.append(rate if len(done) == len(pdfs) else None)
        cells.append(
            f"{rate:.2f}" + ("" if len(done) == len(pdfs) else f" ({len(done)} of {len(pdfs)} PDFs)")
        )
    table_row("seconds per PDF page", _bold_best(cells, rates, higher=False))

    cells = []
    for t in tools:
        if info[t]["status"] == "no results":
            cells.append("no results")
            continue
        es = [e for e in entries(t, real) if e["status"] != "n/a"]
        failed = sum(e["status"] in ("error", "not run") for e in es)
        timed_out = sum(e["status"] == "timeout" for e in es)
        cells.append(f"{failed} / {timed_out}")
    table_row("failures / timeouts", cells)

    lines += [
        "",
        "Recall rows average the documents each tool converted (the scanned PDF has its own row "
        "below). Marker and MinerU are PDF-first tools: a format they don't accept is shown as n/a, "
        "not as a failure, so their averages cover fewer formats than the other three. Bold marks the "
        "best figure in a row among the tools that converted every document it covers.",
        "",
        "## By format",
        "",
        "| | " + " | ".join(info[t]["label"] for t in tools) + " |",
        "|---|" + "---:|" * len(tools),
    ]
    for family, title in FAMILIES:
        subset = [d for d in real if d["family"] == family]
        if not subset:
            continue
        if family == "pdf":
            _single(lines, tools, info, subset, f"{title} ({len(subset)}) text recall", "text_recall")
            _single(lines, tools, info, subset, "PDF heading recall", "heading_recall")
            cells = []
            for t in tools:
                done = converted(t, subset)
                cells.append(str(sum(d["tools"][t].get("tables_found", 0) for d in done)) if done else "—")
            table_row("PDF tables found (no automatic truth)", cells)
        elif family == "scanned":
            _single(
                lines,
                tools,
                info,
                subset,
                f"{title} ({len(subset)}) text recall of a hand-transcribed passage",
                "text_recall",
            )
        elif family == "xlsx":
            _multi(
                lines,
                tools,
                info,
                subset,
                f"{title} ({len(subset)}) text / table cells",
                ("text_recall", "cell_recall"),
            )
        elif family == "other":
            _single(lines, tools, info, subset, f"{title} ({len(subset)}) text recall", "text_recall")
        else:
            label = "text / headings / table cells" if family == "docx" else "text / headings / cells"
            _multi(
                lines,
                tools,
                info,
                subset,
                f"{title} ({len(subset)}) {label}",
                ("text_recall", "heading_recall", "cell_recall"),
            )

    if refs:
        lines += ["", *_same_machine(tools, info)]
    lines += ["", *_speed(tools, info, pdfs + scanned)]
    lines += ["", *_failures(tools, info, real, data.get("missing", []))]
    lines += ["", *_versions(tools, info)]
    lines += ["", *_method(data, scanned, timed)]
    if details_link:
        lines += [
            "",
            f"Full per-document results: [`{details_link}`]({details_link})"
            + (f", raw scores: [`{json_link}`]({json_link})." if json_link else "."),
        ]
    else:
        lines += ["", "## Every document", "", *render_details(data).split("\n")[2:]]
    lines += ["", *_different_category()]
    return "\n".join(lines).rstrip() + "\n"


def _cell(tool: str, info: dict, subset: list[dict], keys: tuple[str, ...]) -> tuple[str, float | None]:
    if info[tool]["status"] == "no results":
        return "—", None
    took = [d for d in subset if d["tools"][tool]["status"] != "n/a"]
    if not took:
        return "n/a", None
    done = [d for d in took if d["tools"][tool]["ok"]]
    if not done:
        if len(took) == 1:
            return f"✗ {_cell_text(took[0]['tools'][tool]['error'] or 'failed')[:40]}", None
        return f"✗ 0 of {len(took)} converted", None
    values = [_pct(d["tools"][tool].get(k) for d in done) for k in keys]
    if len(keys) == 1:
        text = _fmt_pct(values[0])
    else:
        parts = ["—" if v is None else f"{v:.0f}" for v in values]
        text = " / ".join(parts) + "%"
    notes = []
    if len(done) < len(took):
        notes.append(f"{len(done)} of {len(took)} converted")
    if len(took) < len(subset):
        notes.append(f"{len(subset) - len(took)} n/a")
    if notes:
        text += f" ({', '.join(notes)})"
    return text, values[0] if len(keys) == 1 and len(done) == len(took) else None


def _single(lines, tools, info, subset, label, key) -> None:
    pairs = [_cell(t, info, subset, (key,)) for t in tools]
    cells = _bold_best([c for c, _ in pairs], [v for _, v in pairs])
    lines.append(f"| {label} | " + " | ".join(cells) + " |")


def _multi(lines, tools, info, subset, label, keys) -> None:
    lines.append(f"| {label} | " + " | ".join(_cell(t, info, subset, keys)[0] for t in tools) + " |")


def _cpu_models(info: dict) -> dict[str, list[str]]:
    """CPU model -> labels of the tools that ran on it, in tool order."""
    seen: dict[str, list[str]] = {}
    for i in info.values():
        r = i.get("runner")
        if r:
            seen.setdefault(r.get("cpu") or "unknown CPU", []).append(i["label"])
    return seen


def _has_references(info: dict) -> bool:
    return any("reference" in i for i in info.values())


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _times(ratio: float) -> str:
    """A multiple of Papyrus's time: 60×, 8.0×, 0.83×."""
    if ratio >= 9.95:
        return f"{ratio:.0f}×"
    if ratio >= 0.995:
        return f"{ratio:.1f}×"
    return f"{ratio:.2g}×"


def _speed_phrase(ratio: float) -> str:
    if ratio > 1 and _times(ratio) != "1.0×":
        return f"{_times(ratio)} slower"
    if ratio < 1 and _times(1 / ratio) != "1.0×":
        return f"{_times(1 / ratio)} faster"
    return "about the same speed"


def _vs_papyrus(tool: str, info: dict) -> dict:
    """A tool's same-machine comparison: the ratio, whether it is same-machine, and why not."""
    i = info[tool]
    reference = i.get("reference")
    out = {"ratio": None, "same": False, "reason": None, "note": None, "cmp": None}
    if reference is None:
        return {**out, "reason": "no Papyrus reference in its results", "note": "no reference"}
    cmp = reference.get("against_papyrus") or {}
    out["cmp"] = cmp
    if cmp.get("ratio_of_medians") is None:
        if reference.get("load_error"):
            reason = "its Papyrus reference failed to load"
        elif not cmp.get("documents"):
            reason = "no document converted by both"
        else:
            reason = "Papyrus's median time on its machine rounds to 0 s"
        return {**out, "reason": reason}
    out["ratio"] = cmp["ratio_of_medians"]
    tool_cpu = (i.get("runner") or {}).get("cpu")
    ref_cpu = (reference.get("runner") or {}).get("cpu")
    if not tool_cpu or not ref_cpu:
        return {**out, "reason": "the CPU was not recorded for both runs", "note": "CPU not recorded"}
    if tool_cpu != ref_cpu:
        reason = f"its Papyrus reference recorded a different CPU: {ref_cpu}, against {tool_cpu} for the tool"
        return {**out, "reason": reason, "note": "different CPUs"}
    return {**out, "same": True}


def _vs_papyrus_cell(tool: str, info: dict) -> str:
    """The summary row's cell: the tool's median time as a multiple of Papyrus's on its machine."""
    if tool == "papyrus":
        return "1×"
    if info[tool]["status"] == "no results":
        return "—"
    v = _vs_papyrus(tool, info)
    if v["ratio"] is None:
        return f"— ({v['note']})" if v["note"] else "—"
    return _times(v["ratio"]) + (f" ({v['note']})" if v["note"] else "")


def _same_machine(tools: list[str], info: dict) -> list[str]:
    lines = [
        "## Speed against Papyrus on the same machine",
        "",
        "GitHub gives every job its own machine, so the absolute times in the other tables come from "
        "whichever CPU each job got. To compare speed without that difference, each tool's job also "
        "installed Papyrus in a separate virtual environment and converted the same corpus with it on "
        "the same machine, after the tool had finished (so Papyrus never warmed a cache for the tool). "
        "The headline figure is the **ratio of median times**: the tool's median seconds per document "
        "divided by Papyrus's, both taken over only the documents that both converted on that machine. "
        "Above 1× the tool is slower than Papyrus; below 1×, faster. The median of the per-document "
        "ratios (the tool's time on a document divided by Papyrus's time on the same document) is shown "
        "beside it. A ratio is called same-machine only when both runs recorded the same CPU.",
        "",
        "| tool | against Papyrus, same machine | documents both converted | median seconds, tool / "
        "Papyrus | median of per-document ratios | CPU |",
        "|---|---|---:|---:|---:|---|",
    ]
    papyrus_version = (info.get("papyrus") or {}).get("version")
    for t in tools:
        if t == "papyrus" or info[t]["status"] == "no results":
            continue
        i = info[t]
        v = _vs_papyrus(t, info)
        reference = i.get("reference")
        tool_cpu = (i.get("runner") or {}).get("cpu")
        if reference is None:
            lines.append(
                f"| {i['label']} | no same-machine reference | — | — | — | "
                f"{_cell_text(tool_cpu or 'not recorded')} |"
            )
            continue
        cmp = v["cmp"] or {}
        ref_cpu = (reference.get("runner") or {}).get("cpu")
        if v["same"]:
            machine = f"{tool_cpu} (both runs)"
        elif tool_cpu and ref_cpu and tool_cpu != ref_cpu:
            machine = (
                f"tool: {tool_cpu}; reference: {ref_cpu} (recorded a different CPU, so not same-machine)"
            )
        elif tool_cpu and ref_cpu:
            machine = tool_cpu
        else:
            machine = "not recorded for both runs" + (
                ", so not same-machine" if v["ratio"] is not None else ""
            )
        notes = []
        if not reference.get("complete", True):
            notes.append("the reference run did not finish")
        if reference.get("version") and papyrus_version and reference["version"] != papyrus_version:
            notes.append(f"reference Papyrus {reference['version']}")
        machine += "".join(f"; {n}" for n in notes)
        if v["ratio"] is None:
            medians = "—"
            if cmp.get("tool_median_s") is not None:
                medians = f"{cmp['tool_median_s']:.2f} / {cmp['papyrus_median_s']:.2f}"
            lines.append(
                f"| {i['label']} | {v['reason']} | {cmp.get('documents', 0)} | {medians} | — | "
                f"{_cell_text(machine)} |"
            )
            continue
        per_doc = cmp.get("median_of_ratios")
        lines.append(
            f"| {i['label']} | {_speed_phrase(v['ratio'])} | {cmp['documents']} | "
            f"{cmp['tool_median_s']:.2f} / {cmp['papyrus_median_s']:.2f} | "
            f"{'—' if per_doc is None else _times(per_doc)} | {_cell_text(machine)} |"
        )
    return lines


def _fairness_sentence(info: dict, timed: list[str] | None = None) -> str:
    cpus = _cpu_models(info)
    if timed is not None and _has_references(info):
        return _fairness_with_references(info, timed, cpus)
    if len(cpus) <= 1:
        return "every tool ran on the same runner type, so the ratios are fair."
    parts = "; ".join(f"{', '.join(labels)} on {cpu}" for cpu, labels in cpus.items())
    return (
        "every tool ran in its own job and GitHub assigned the machines, which did not all have the "
        f"same CPU ({parts}). Speed comparisons are across different CPUs, so a ratio between two "
        "tools includes the difference between their CPUs; recall and the other scores do not depend "
        "on the CPU."
    )


def _fairness_with_references(info: dict, timed: list[str], cpus: dict[str, list[str]]) -> str:
    """The caveat when at least one tool's job ran a same-machine Papyrus reference."""
    same = [t for t in timed if _vs_papyrus(t, info)["same"]]
    lacking = [t for t in timed if t not in same]
    sentences = []
    if same:
        who = "" if not lacking else f" for {_join([info[t]['label'] for t in same])}"
        sentences.append(
            f"the speed ratios against Papyrus are same-machine{who}: each tool's job also converted the "
            'corpus with Papyrus on the same machine, after the tool ("Speed against Papyrus on the same '
            'machine"), so those ratios include no difference in CPU.'
        )
    if len(cpus) <= 1:
        sentences.append("Every job ran on the same runner type and CPU model.")
    else:
        parts = "; ".join(f"{', '.join(labels)} on {cpu}" for cpu, labels in cpus.items())
        sentences.append(
            "The absolute times in the other rows come from each job's own machine, and those CPUs "
            f"differed ({parts}), so comparing absolute times across columns includes the difference "
            "between CPUs."
        )
    if lacking:
        reasons = _join([f"{info[t]['label']} ({_vs_papyrus(t, info)['reason']})" for t in lacking])
        group = ["papyrus", *lacking] if info.get("papyrus", {}).get("runner") else lacking
        models: dict[str, list[str]] = {}
        for t in group:
            if info[t].get("runner"):
                models.setdefault(info[t]["runner"].get("cpu") or "unknown CPU", []).append(info[t]["label"])
        whose = "its" if len(lacking) == 1 else "their"
        if len(models) <= 1:
            where = f" on separate machines with the same CPU model ({next(iter(models))})" if models else ""
            sentences.append(
                f"No same-machine ratio for {reasons}: {whose} speed against Papyrus is compared across "
                f"jobs{where}."
            )
        else:
            parts = "; ".join(f"{', '.join(labels)} on {cpu}" for cpu, labels in models.items())
            sentences.append(
                f"No same-machine ratio for {reasons}: {whose} speed against Papyrus is compared across "
                f"jobs ({parts}), so a ratio includes the difference between their CPUs."
            )
    sentences.append("Recall and the other scores do not depend on the CPU.")
    text = " ".join(sentences)
    return text[0].lower() + text[1:]


def _runner_line(info: dict) -> str:
    seen = {}
    for i in info.values():
        r = i.get("runner")
        if r:
            seen.setdefault((r.get("cpu"), r.get("cores"), r.get("memory_gb")), []).append(i["label"])
    if not seen:
        return "Runner: not recorded."

    def describe(key) -> str:
        cpu, cores, memory = key
        text = f"{cpu}, {cores} cores"
        return text + (f", {memory} GB RAM" if memory else "")

    if len(seen) == 1:
        return f"Runner (every job): {describe(next(iter(seen)))}."
    parts = [f"{', '.join(labels)} on {describe(key)}" for key, labels in seen.items()]
    return (
        "Runners: GitHub assigns a machine to each job, and they differed this run — "
        + "; ".join(parts)
        + ". Compare times with that in mind."
        + (
            " Each tool's job also ran Papyrus on the same machine after the tool; the speed ratios "
            "against Papyrus below come from that run."
            if _has_references(info)
            else ""
        )
    )


def _speed(tools: list[str], info: dict, subset: list[dict]) -> list[str]:
    lines = [
        "## Seconds per page",
        "",
        "Seconds per PDF page, per document: the time to convert it divided by its page count "
        "(pages counted with PyMuPDF). [`PROFILE.md`](PROFILE.md) profiles Papyrus alone on generated "
        "PDFs from 10 to 500 pages, time and memory per page, on a laptop; the figures here are every "
        "tool on the same real documents on the runner.",
        "",
        "| document | pages | " + " | ".join(info[t]["label"] for t in tools) + " |",
        "|---|---:|" + "---:|" * len(tools),
    ]
    for d in subset:
        cells = []
        for t in tools:
            e = d["tools"][t]
            if e["ok"] and d["pages"] and e["seconds"] is not None:
                cells.append(f"{e['seconds'] / d['pages']:.2f}")
            elif e["status"] == "n/a":
                cells.append("n/a")
            elif e["status"] == "timeout":
                cells.append("timeout")
            elif e["status"] == "no results":
                cells.append("—")
            else:
                cells.append("✗")
        name = d["name"] + (" (scanned)" if d["family"] == "scanned" else "")
        lines.append(f"| {name} | {d['pages'] or '?'} | " + " | ".join(cells) + " |")
    return lines


def _where(where: str | None, harness: bool | None) -> str:
    """Where a failure was raised, flagged when it was the harness."""
    if not where:
        return ""
    return f" (raised at `{_cell_text(where)}`{', in the harness, not the tool' if harness else ''})"


def _harness_failures(tools: list[str], info: dict, real: list[dict]) -> int:
    """How many failures were raised in bench/convert_all.py itself."""
    total = 0
    for t in tools:
        if info[t].get("load_error_harness"):
            total += 1
        total += sum(bool(d["tools"][t].get("harness")) for d in real if not d["tools"][t]["ok"])
    return total


def _failures(tools: list[str], info: dict, real: list[dict], missing: list[str]) -> list[str]:
    lines = [
        "## Failures and timeouts",
        "",
        "Every document a tool accepted and did not convert, grouped by error. "
        "(The two deliberately corrupt fuzzer files are left out: refusing them is correct.)",
        "",
    ]
    for t in tools:
        label = info[t]["label"]
        if info[t]["status"] == "no results":
            lines.append(
                f"- **{label}**: no results — its job wrote no results.json (the install failed, or the "
                "job was cancelled before converting). Every document counts as not converted."
            )
            continue
        took = [d for d in real if d["tools"][t]["status"] != "n/a"]
        failed = [d for d in took if not d["tools"][t]["ok"]]
        if info[t].get("load_error"):
            lines.append(
                f"- **{label}** failed to load: `{_cell_text(info[t]['load_error'])}`"
                f"{_where(info[t].get('load_error_where'), info[t].get('load_error_harness'))} — "
                f"{len(failed)} of {len(took)} documents not converted."
            )
            continue
        if not failed:
            lines.append(f"- **{label}**: none.")
            continue
        groups: dict[tuple, list[str]] = {}
        for d in failed:
            e = d["tools"][t]
            key = (e["error"] or "failed", e.get("where"), bool(e.get("harness")))
            groups.setdefault(key, []).append(d["name"])
        for (error, where, harness), names in groups.items():
            shown = ", ".join(names[:8]) + (f" and {len(names) - 8} more" if len(names) > 8 else "")
            lines.append(
                f"- **{label}**: `{_cell_text(error)}`{_where(where, harness)} — "
                f"{len(names)} of {len(took)} documents: {shown}"
            )
    if missing:
        lines.append(f"- Not downloaded, so in no tool's run: {', '.join(missing)}")
    return lines


def _versions(tools: list[str], info: dict) -> list[str]:
    lines = ["## Versions and modes", ""]
    for t in tools:
        i = info[t]
        if i.get("version"):
            version = i["version"]
        elif pinned_version(t):
            version = f"{pinned_version(t)} (pinned; no results, so not confirmed installed)"
        else:
            version = "(no results)"
        source = ""
        if t == "papyrus":
            source = "this repository" + (f", commit `{i['commit'][:12]}`" if i.get("commit") else "") + "; "
        lines.append(f"- **{NAMES.get(t, t)}** {version} — {source}{HOW.get(t, 'default options')}.")
    lines += [
        "",
        "Every version is pinned in [`requirements/`](requirements/) (Papyrus installs from the "
        "repository), and the workflow is "
        "[`.github/workflows/bench.yml`](../.github/workflows/bench.yml).",
    ]
    return lines


def _method(data: dict, scanned: list[dict], timed: list[str] | None = None) -> list[str]:
    limit = next((i.get("time_limit_s") for i in data["tools"].values() if i.get("time_limit_s")), 300)
    lines = [
        "## Method",
        "",
        "- **Corpus:** [`corpus.json`](corpus.json) — arXiv papers, IRS forms and Publication 15, "
        "Federal Reserve projections, a scanned 1965 telegram from the National Archives, Apache POI's "
        "user-reported Word/PowerPoint/Excel files, Wikipedia and Python docs pages, an EPUB, a "
        "notebook and a large CSV. The corpus stores links, not files.",
        "- **Ground truth** (`score.py`): Word heading styles and table cells (python-docx, merged cells "
        "counted once); PowerPoint slide titles and tables (python-pptx); every Excel cell (openpyxl, "
        "cached values); HTML `h1`–`h6` and `<td>/<th>`; for digital PDFs, text from `pdftotext` "
        "(Poppler, which no tool here uses) and headings from the PDF's own bookmarks. PDF tables have "
        "no automatic truth and are reported as counts.",
    ]
    for d in scanned:
        words = data.get("scanned_truth_words", {}).get(d["name"], 0)
        lines.append(
            f"- **Scanned PDF** (`{d['name']}`): an image with no text layer, so there is no automatic "
            f"truth. Its truth is a passage of {words} words transcribed by hand from the page and kept in "
            "`corpus.json`; the score is the share of those words in the output. Papyrus has opt-in OCR "
            "(`papyrus-engine[ocr]` with Tesseract), but like every tool here it ran with its default "
            "settings, so OCR was off: this row shows what each tool does with a scan out of the box."
        )
    lines += [
        "- **Metrics:** text recall = share of the reference's words present (multiset of lowercase "
        "alphanumeric tokens); heading recall = share of true headings present as Markdown headings; "
        "table cell recall = share of non-empty true cells present inside a Markdown table. YAML "
        "frontmatter and HTML comments are stripped from every output first, so no tool is credited "
        "for metadata.",
        "- **Timing:** each tool is loaded once and warmed up on a small file first (model loading and "
        "downloads are not counted): the smallest Word file, or for Marker and MinerU the smallest PDF. "
        f"Then each document runs alone with a {limit} s limit; past it, the document is a timeout. "
        "The tool runs in a worker process: one stuck where the limit's alarm can't reach (native "
        "code) is killed and restarted, and one that crashes fails only that document.",
        "",
        "What the numbers say about Papyrus, where it loses and why, and the bugs the benchmark found "
        "in it are in [`ANALYSIS.md`](ANALYSIS.md).",
        "",
        "## Caveats",
        "",
        "The corpus is small, chosen for variety, not size. A GitHub runner is slower than a laptop, so "
        "absolute seconds are higher than a desktop's; "
        + _fairness_sentence(data["tools"], timed)
        + " Every tool ran on CPU; Docling, Marker and MinerU would all be much faster on "
        "a GPU, and Marker balanced is meant for one. Recall measures what survives, not reading order "
        "or Markdown quality beyond headings and tables. The observations in "
        "[`ANALYSIS.md`](ANALYSIS.md) are written by hand and may lag a fresh run of these tables.",
        "",
        "## Reproduce",
        "",
        "Run the **Benchmark** workflow by hand (`workflow_dispatch`); it uploads this report. Locally, "
        "each tool in its own venv:",
        "",
        "```sh",
        "python bench/fetch.py corpus/",
        "python bench/convert_all.py papyrus corpus/ out/      # venv: pip install .",
        "python bench/convert_all.py marker-fast corpus/ out/  # venv: -r bench/requirements/marker.txt",
        "python bench/score.py corpus/ out/ RESULTS.md",
        "```",
    ]
    return lines


def _different_category() -> list[str]:
    return [
        "## A different category: AI-assisted services",
        "",
        "LlamaParse, Reducto and Mistral OCR are hosted services that send each document to their own "
        "models. They are not in the tables above because they don't run under this method: locally, on "
        "the same CPU runner, with no document leaving it. Marker balanced is in the tables because it "
        "does run that way — its vision-language model runs on the runner itself.",
    ]


def render_details(data: dict) -> str:
    tools = list(data["tools"])
    info = data["tools"]
    lines = [
        "# Every document",
        "",
        "| document | " + " | ".join(info[t]["label"] for t in tools) + " |",
        "|---|" + "---|" * len(tools),
    ]
    for d in data["documents"]:
        cells = []
        for t in tools:
            e = d["tools"][t]
            if e["status"] == "n/a":
                cells.append("n/a")
            elif not e["ok"]:
                cells.append(f"✗ {_cell_text(e['error'] or '')[:40]}")
            elif d["fuzz"]:
                cells.append("✓ (corrupt input)")
            else:
                parts = [f"text {e['text_recall'] * 100:.0f}%" if e.get("text_recall") is not None else None]
                if e.get("heading_recall") is not None:
                    parts.append(f"h {e['heading_recall'] * 100:.0f}%")
                if e.get("cell_recall") is not None:
                    parts.append(f"cells {e['cell_recall'] * 100:.0f}%")
                parts.append(f"{e.get('tables_found', 0)} tbl")
                if e["seconds"] is not None:
                    parts.append(f"{e['seconds']:.1f}s")
                cells.append(" · ".join(p for p in parts if p))
        lines.append(f"| {d['name'][:48]} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("corpus", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("report", type=Path, nargs="?", help="RESULTS.md to write (default <out>/report.md)")
    parser.add_argument("--json", type=Path, help="results JSON to write (default <out>/results.json)")
    parser.add_argument("--details", type=Path, help="write the per-document table here, not in the report")
    parser.add_argument(
        "--expect", default=",".join(ORDER), help="tools that get a column even without results"
    )
    args = parser.parse_args()

    report = args.report or args.out / "report.md"
    json_path = args.json or args.out / "results.json"
    details_link = json_link = None
    if args.details:
        details_link = os.path.relpath(args.details, report.parent)
        json_link = os.path.relpath(json_path, report.parent)
    expect = [t for t in args.expect.split(",") if t]
    text, data = build(args.corpus, args.out, expect, details_link=details_link, json_link=json_link)

    for path in (report, json_path, *([args.details] if args.details else [])):
        path.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(text)
    json_path.write_text(json.dumps(data, indent=2))
    if args.details:
        args.details.write_text(render_details(data))
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
