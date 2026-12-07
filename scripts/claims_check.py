#!/usr/bin/env python3
"""The public claims ledger: every factual claim Papyrus makes, with its evidence.

    python scripts/claims_check.py            # check; exit 1 on a bad claim or a stale docs/claims.md
    python scripts/claims_check.py --write    # regenerate docs/claims.md (still exits 1 on a bad claim)

Claims are collected from the homepage (web/lib/claims.ts), the README, the
format pages (web/lib/format-pages.ts), /pricing and /cloud (their pages,
web/lib/plans.ts and web/lib/limits.ts), /privacy (web/lib/privacy.ts, with the cites of
docs/privacy-evidence.md), /sponsor, /security and the docs/*.md pages. A claim is a
sentence (or table row) with a figure (a number with a unit) or a comparative
(faster, fastest, leads, more ... than). Each is paired with evidence:

- a figure must equal a figure some source states: a constant in
  web/lib/limits.ts, a Python default, web/content/plans.json, a formats.json
  limit, or a RESULTS.md row;
- a comparative must hold in bench/RESULTS.md, or in bench/results/results.json for
  per-format speed (scores.json before the benchmark refresh renamed it);
- a homepage claim links to a page that exists, and the page has the anchor.

Benchmark numbers are read from bench/RESULTS.md at check time; nothing here
knows today's figures. The script uses only the standard library.
"""

# ruff: noqa: E501  (evidence strings and patterns read better unbroken)
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import statistics
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = "docs/claims.md"

# ---------------------------------------------------------------------------
# Figures: a number with a unit
# ---------------------------------------------------------------------------

NUMBER = r"\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?"
UNITS = (
    r"%|×|MB|GB|KB|pages?|slides?|seconds?|secs?|s|minutes?|hours?|words?|requests?|keys?|rows?|"
    r"columns?|characters?|members?|redirects?|(?:Free\s+)?conversions?|PDFs?|(?:real\s+public\s+)?documents?"
)
QUANTITY = re.compile(rf"(?<![\w.])(?P<num>{NUMBER})[\s-]?(?P<unit>{UNITS})(?![A-Za-z])")

CANON = {
    "%": "percent", "×": "x", "mb": "mb", "gb": "gb", "kb": "kb",
    "page": "pages", "pages": "pages", "slide": "slides", "slides": "slides",
    "s": "seconds", "sec": "seconds", "secs": "seconds", "second": "seconds", "seconds": "seconds",
    "minute": "minutes", "minutes": "minutes", "hour": "hours", "hours": "hours",
    "word": "words", "words": "words", "request": "requests", "requests": "requests",
    "key": "keys", "keys": "keys", "row": "rows", "rows": "rows", "column": "columns", "columns": "columns",
    "character": "characters", "characters": "characters", "member": "members", "members": "members",
    "redirect": "redirects", "redirects": "redirects", "conversion": "conversions", "conversions": "conversions",
    "pdf": "pdfs", "pdfs": "pdfs", "document": "documents", "documents": "documents",
}  # fmt: skip

COMPARATIVE = re.compile(
    r"\b(fastest|slowest|fewer|better than|best|beats?|outperforms?|leads?|more of\b[^.]*\bthan)\b"
    r"|\b(?:faster|slower) than (?:MarkItDown|Docling|Marker|MinerU|Papyrus)\b|\d\s?×\s+(?:faster|slower)|\b(?:times|x) (?:faster|slower)\b"
    r"|\bthan (?:MarkItDown|Docling|Marker|MinerU)\b",
    re.I,
)  # fmt: skip


RUN_LINE = re.compile(r"\bRun \d{4}-\d{2}-\d{2}")


def canon_unit(raw: str) -> str:
    raw = re.sub(r"^(?:free|real public)\s+", "", raw.strip(), flags=re.I)
    return CANON.get(raw.lower(), raw.lower())


def to_number(text: str) -> float:
    return float(text.replace(",", ""))


def quantities(text: str) -> list[tuple[str, float, str]]:
    """Every ``(as written, value, unit)`` figure in ``text``."""
    out = []
    for m in QUANTITY.finditer(text):
        out.append((m.group(0).strip(), to_number(m.group("num")), canon_unit(m.group("unit"))))
    return out


def plain(text: str) -> str:
    """Markdown with its link targets, URLs, code spans and emphasis taken off."""
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"`[^`]*`", "", text)
    return text.replace("**", "").replace("__", "").replace("[", "").replace("]", "")


# ---------------------------------------------------------------------------
# The ledger's data model
# ---------------------------------------------------------------------------


@dataclass
class Claim:
    group: str  # a heading of the ledger
    where: str  # where a visitor reads it
    text: str
    evidence: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    @property
    def checked(self) -> bool:
        return bool(self.evidence) and not self.problems


class Facts:
    """Figures the repo's own sources state: ``(value, unit)`` with where it is stated."""

    def __init__(self) -> None:
        self.items: list[tuple[float, str, str]] = []
        #: A fact with hints (a bare 60 seconds, say) backs only a claim that mentions one of its words.
        self.hints: dict[str, tuple[str, ...]] = {}
        #: A fact with a domain (hosted, local, dev) backs only a claim about that domain.
        self.domains: dict[str, str] = {}

    def add(
        self,
        value: float,
        unit: str,
        evidence: str,
        hints: tuple[str, ...] = (),
        domain: str | None = None,
    ) -> None:
        self.items.append((float(value), unit, evidence))
        if hints:
            self.hints[evidence] = hints
        if domain:
            self.domains[evidence] = domain

    def match(
        self, value: float, unit: str, text: str = "", domains: frozenset[str] = frozenset()
    ) -> tuple[list[str], list[str]]:
        """``(evidence, held back)``: sources that back the figure, and same-figure sources of another domain."""
        found = {ev for v, u, ev in self.items if u == unit and math.isclose(v, value)}
        lowered = text.lower()
        backed, held = [], []
        for ev in sorted(found):
            hints = self.hints.get(ev)
            if hints and not any(h in lowered for h in hints):
                continue
            domain = self.domains.get(ev)
            if domain and domain not in domains:
                held.append(ev)
            else:
                backed.append(ev)
        return backed, held

    def values(self, unit: str) -> list[float]:
        return sorted({v for v, u, _ in self.items if u == unit})

    def value_of(self, unit: str, needle: str) -> float | None:
        for v, u, ev in self.items:
            if u == unit and needle in ev:
                return v
        return None


def read(root: Path, rel: str) -> str:
    path = root / rel
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def rel_exists(root: Path, rel: str) -> bool:
    return (root / rel).exists()


# ---------------------------------------------------------------------------
# Evidence: the benchmark
# ---------------------------------------------------------------------------


def norm_label(label: str) -> str:
    label = label.replace("**", "").strip().lower()
    return re.sub(r"\(of (\d+)(?: real documents)?\)", r"(of \1)", label)


@dataclass
class Results:
    text: str
    tools: list[str]  # the header's tool names, as written: "Papyrus 0.1.0"
    rows: dict[str, list[str]]  # normalised label -> cells, bold markers off
    intro: str  # the paragraph that says what was run, and where

    def column(self, tool: str) -> int | None:
        for i, name in enumerate(self.tools):
            if name == tool:
                return i
        for i, name in enumerate(self.tools):
            if name.lower().startswith(tool.lower()):
                return i
        return None

    def find_row(self, pattern: str) -> dict[str, str] | None:
        """A row whose label matches ``pattern``, as ``{tool name: cell}``."""
        for label, cells in self.rows.items():
            if re.fullmatch(pattern, label):
                out: dict[str, str] = {}
                for name, cell in zip(self.tools, cells, strict=False):
                    out.setdefault(
                        name.split()[0], cell
                    )  # a tool run in two modes: the first column keeps the key
                return out
        return None

    def documents(self) -> int | None:
        m = re.search(r"(\d+) real public documents", self.text)
        return int(m.group(1)) if m else None

    def pdfs(self) -> int | None:
        m = re.search(r"seconds for all (\d+) pdfs", " ".join(self.rows).lower())
        return int(m.group(1)) if m else None

    def run_date(self) -> str | None:
        m = re.search(r"Run (\d{4}-\d{2}-\d{2})", self.text)
        return m.group(1) if m else None


def parse_results(text: str) -> Results:
    tools: list[str] = []
    rows: dict[str, list[str]] = {}
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not tools and cells and cells[0] == "" and len(cells) > 1:
            tools = [c.replace("**", "") for c in cells[1:]]
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        if tools and len(cells) == len(tools) + 1:
            rows.setdefault(norm_label(cells[0]), [c.replace("**", "").strip() for c in cells[1:]])
    paragraphs = re.split(r"\n\s*\n", text)
    intro = " ".join(p for p in paragraphs if re.search(r"Run \d{4}-\d{2}-\d{2}", p)).replace("\n", " ")
    return Results(text, tools, rows, intro)


def first_number(cell: str) -> float | None:
    m = re.search(r"\d+(?:\.\d+)?", cell.replace(",", ""))
    return float(m.group(0)) if m else None


def numbers_in(cell: str) -> list[float]:
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", cell)]


Check = tuple[bool, str]  # (holds, evidence or the problem)


def pdf_seconds(res: Results) -> dict[str, float] | None:
    row = res.find_row(r"seconds for all \d+ pdfs")
    if not row:
        return None
    return {t: v for t, c in row.items() if (v := first_number(c)) is not None and not c.startswith("—")}


def rule_times_faster(res: Results, tool: str, claimed: int) -> Check:
    secs = pdf_seconds(res)
    if not secs or "Papyrus" not in secs:
        return False, "RESULTS.md has no 'seconds for all N PDFs' row for Papyrus"
    other = next((t for t in secs if t.lower() == tool.lower()), None)
    if other is None:
        return False, f"RESULTS.md has no PDF seconds for {tool}"
    times = math.floor(secs[other] / secs["Papyrus"])
    if times != claimed:
        return False, f"RESULTS.md says {times}× ({secs[other]:g} s / {secs['Papyrus']:g} s), not {claimed}×"
    return (
        True,
        f"RESULTS.md 'seconds for all {res.pdfs()} PDFs': {other} {secs[other]:g} s, Papyrus {secs['Papyrus']:g} s",
    )


def _all_rows(res: Results, pattern: str) -> dict[str, str] | None:
    """Every column of a row, for comparisons: keyed by the tool's first word, except that a
    tool run in two modes (Marker fast and Marker balanced) keeps its second column under the
    full header name, so no column drops out of a "best" or "fastest" check."""
    for label, cells in res.rows.items():
        if re.fullmatch(pattern, label):
            out: dict[str, str] = {}
            for name, cell in zip(res.tools, cells, strict=False):
                out[name.split()[0] if name.split()[0] not in out else name] = cell
            return out
    return None


def rule_pdf_text_leads(res: Results) -> Check:
    row = _all_rows(res, r"pdf \(\d+\) text recall")
    if not row or "Papyrus" not in row:
        return False, "RESULTS.md has no PDF text recall row"
    mine = first_number(row["Papyrus"])
    better = [t for t, c in row.items() if t != "Papyrus" and (first_number(c) or 0) >= (mine or 0)]
    if better:
        return False, f"PDF text recall: {', '.join(better)} is not below Papyrus ({row['Papyrus']})"
    return True, "RESULTS.md 'PDF text recall' row: " + ", ".join(f"{t} {c}" for t, c in row.items())


def rule_pdf_headings_all(res: Results) -> Check:
    row = _all_rows(res, r"pdf heading recall")
    if not row or "Papyrus" not in row:
        return False, "RESULTS.md has no PDF heading recall row"
    if first_number(row["Papyrus"]) != 100:
        return False, f"PDF heading recall is {row['Papyrus']}, not 100%"
    return True, f"RESULTS.md 'PDF heading recall' row: Papyrus {row['Papyrus']}"


def rule_matches_docling(res: Results) -> Check:
    problems, seen = [], []
    heading = res.find_row(r"pdf heading recall")
    if not heading or "Docling" not in heading:
        return False, "RESULTS.md has no PDF heading recall row for Docling"
    if (first_number(heading["Papyrus"]) or 0) < (first_number(heading["Docling"]) or 0):
        problems.append(f"PDF headings: Papyrus {heading['Papyrus']}, Docling {heading['Docling']}")
    seen.append("PDF heading recall")
    word = res.find_row(r"word \(\d+\) text / headings / table cells")
    if not word or "Docling" not in word:
        return False, "RESULTS.md has no Word row for Docling"
    for name, mine, theirs in zip(
        ("text", "headings", "cells"), numbers_in(word["Papyrus"]), numbers_in(word["Docling"]), strict=False
    ):
        if mine < theirs:
            problems.append(f"Word {name}: Papyrus {mine:g}, Docling {theirs:g}")
    seen.append("Word text / headings / table cells")
    if problems:
        return False, "; ".join(problems)
    return True, "RESULTS.md rows: " + ", ".join(seen)


def _numeric(cell: str) -> float | None:
    return None if cell.startswith("—") else first_number(cell)


def rule_fastest_median(res: Results) -> Check:
    row = _all_rows(res, r"median seconds per document")
    if not row or "Papyrus" not in row:
        return False, "RESULTS.md has no median seconds per document row for Papyrus"
    mine = _numeric(row["Papyrus"])
    slower = {
        t: c
        for t, c in row.items()
        if t != "Papyrus" and (v := _numeric(c)) is not None and mine is not None and v <= mine
    }
    if mine is None or slower:
        return False, "median seconds per document: Papyrus is not the lowest (" + ", ".join(
            f"{t} {c}" for t, c in slower.items()
        ) + ")"
    return True, "RESULTS.md 'median seconds per document' row: " + ", ".join(
        f"{t} {c}" for t, c in row.items()
    )


def rule_best_text_recall(res: Results) -> Check:
    row = _all_rows(res, r"text recall")
    if not row or "Papyrus" not in row:
        return False, "RESULTS.md has no text recall row for Papyrus"
    mine = _numeric(row["Papyrus"])
    better = [t for t, c in row.items() if t != "Papyrus" and (_numeric(c) or 0) >= (mine or 0)]
    if mine is None or better:
        return False, f"text recall: {', '.join(better)} is not below Papyrus ({row['Papyrus']})"
    return True, "RESULTS.md 'text recall' row: " + ", ".join(f"{t} {c}" for t, c in row.items())


def rule_best_text_recall_of_complete(res: Results, figure: int, done: int, of: int) -> Check:
    """Best text recall among the tools that converted every document they accept, with Marker
    balanced's partial figure stated exactly."""
    recall = _all_rows(res, r"text recall") or {}
    converted = _all_rows(res, r"converted \(of \d+[^)]*\)") or {}
    total = res.documents()

    def complete(cell: str) -> bool:
        m = re.fullmatch(r"(\d+)(?: of (\d+) accepted)?", cell.strip())
        if not m:
            return False
        return int(m.group(1)) == (int(m.group(2)) if m.group(2) else total)

    if "Papyrus" not in recall or not complete(converted.get("Papyrus", "")):
        return False, "Papyrus did not convert every document"
    mine = _numeric(recall["Papyrus"]) or 0
    rivals = [
        t
        for t in recall
        if t != "Papyrus" and complete(converted.get(t, "")) and (_numeric(recall[t]) or 0) >= mine
    ]
    if rivals:
        return False, f"text recall: {', '.join(rivals)} converted every document and is not below Papyrus"
    header = dict(zip(recall, res.tools, strict=False))  # row key -> full column name
    balanced = next((t for t in recall if "balanced" in header[t].lower()), None)
    if balanced is None:
        return False, "RESULTS.md has no Marker balanced column"
    if (
        _numeric(recall[balanced]) != figure
        or converted.get(balanced, "").strip() != f"{done} of {of} accepted"
    ):
        return False, (
            f"Marker balanced: RESULTS.md says {recall[balanced]} on {converted.get(balanced)}, "
            f"not {figure}% on {done} of {of}"
        )
    return True, "RESULTS.md 'text recall' and 'converted' rows: " + ", ".join(
        f"{t} {recall[t]} ({converted.get(t)})" for t in recall
    )


def rule_markitdown_pdf_structure(res: Results) -> Check:
    secs = pdf_seconds(res) or {}
    heading = res.find_row(r"pdf heading recall") or {}
    if not (secs.get("MarkItDown") and secs.get("Papyrus")) or secs["MarkItDown"] >= secs["Papyrus"]:
        return False, "MarkItDown is not faster than Papyrus on the PDFs in RESULTS.md"
    if _numeric(heading.get("MarkItDown", "—")) != 0:
        return False, f"MarkItDown PDF heading recall is {heading.get('MarkItDown')}, not 0%"
    return True, (
        f"RESULTS.md: MarkItDown {secs['MarkItDown']:g} s and Papyrus {secs['Papyrus']:g} s for all PDFs; "
        f"MarkItDown PDF heading recall {heading['MarkItDown']}"
    )


def _docling_best_cells(res: Results) -> Check:
    cells = _all_rows(res, r"table cell recall") or {}
    mine = _numeric(cells.get("Docling", "—"))
    better = [t for t, c in cells.items() if t != "Docling" and (_numeric(c) or 0) >= (mine or 0)]
    if mine is None or better:
        return False, f"table cell recall: Docling is not the highest ({', '.join(better)})"
    return True, f"Docling table cell recall {cells['Docling']}"


def rule_docling_cells_and_slower_same_machine(res: Results, claimed: int) -> Check:
    """Docling's best table-cell recall, and its same-machine median time over Papyrus's,
    rounded to the whole number the sentence states ("about N× slower ... per document")."""
    ok, ev = _docling_best_cells(res)
    if not ok:
        return ok, ev
    row = _all_rows(res, r"median time vs papyrus, same machine.*") or {}
    if "Docling" not in row:
        return False, "RESULTS.md has no same-machine median time row for Docling"
    if _numeric(row.get("Papyrus", "—")) != 1:
        return False, f"same-machine row: Papyrus is {row.get('Papyrus')}, not the 1× baseline"
    ratio = _numeric(row["Docling"])
    if ratio is None or ratio <= 1:
        return False, f"same-machine row: Docling is {row['Docling']}, not slower than Papyrus"
    if round(ratio) != claimed:
        return (
            False,
            f"RESULTS.md says Docling is {row['Docling']} Papyrus on the same machine, not about {claimed}×",
        )
    return True, f"RESULTS.md: {ev}; median time vs Papyrus, same machine: Docling {row['Docling']}"


def rule_docling_cells_and_slower(res: Results, claimed: int) -> Check:
    ok, ev = _docling_best_cells(res)
    if not ok:
        return ok, ev
    cells = _all_rows(res, r"table cell recall") or {}
    secs = pdf_seconds(res) or {}
    if not (secs.get("Docling") and secs.get("Papyrus")):
        return False, "RESULTS.md has no PDF seconds for Docling and Papyrus"
    ratio = secs["Docling"] / secs["Papyrus"]
    if round(ratio) != claimed:
        return (
            False,
            f"RESULTS.md says {ratio:.1f}× ({secs['Docling']:g} s / {secs['Papyrus']:g} s), not about {claimed}×",
        )
    return (
        True,
        f"RESULTS.md: Docling table cell recall {cells['Docling']}; PDF seconds Docling {secs['Docling']:g}, Papyrus {secs['Papyrus']:g}",
    )


def rule_scan_leaders(res: Results) -> Check:
    row = _all_rows(res, r"scanned pdf \(\d+\) text recall.*") or {}
    vals = {t: v for t, c in row.items() if (v := _numeric(c)) is not None}
    leaders = ("Marker", "MinerU")
    best = {lead: max((v for t, v in vals.items() if t.split()[0] == lead), default=None) for lead in leaders}
    others = [v for t, v in vals.items() if t.split()[0] not in leaders]
    if "Papyrus" not in vals or None in best.values() or any(v >= min(best.values()) for v in others):
        return False, f"scanned PDF: Marker and MinerU are not both above every other tool ({row})"
    return True, "RESULTS.md scanned PDF row: " + ", ".join(f"{t} {c}" for t, c in row.items())


def rule_more_words(res: Results) -> Check:
    """More PDF words than the two tools the claim names (Marker ties Papyrus, so this is not 'leads')."""
    row = _all_rows(res, r"pdf \(\d+\) text recall")
    if not row or not all(t in row for t in ("Papyrus", "MarkItDown", "Docling")):
        return False, "RESULTS.md has no PDF text recall row for Papyrus, MarkItDown and Docling"
    mine = first_number(row["Papyrus"]) or 0
    not_below = [t for t in ("MarkItDown", "Docling") if (first_number(row[t]) or 0) >= mine]
    if not_below:
        return False, f"PDF text recall: {', '.join(not_below)} is not below Papyrus ({row['Papyrus']})"
    return True, "RESULTS.md 'PDF text recall' row: " + ", ".join(
        f"{t} {row[t]}" for t in ("Papyrus", "MarkItDown", "Docling")
    )


#: Where bench/score.py writes its JSON once the benchmark refresh lands, then the earlier committed name.
SCORES_PATHS = ("bench/results/results.json", "bench/results/scores.json")

#: score.py's tool ids and the names RESULTS.md's columns use for them.
TOOL_NAMES = {
    "papyrus": "Papyrus",
    "markitdown": "MarkItDown",
    "docling": "Docling",
    "marker-fast": "Marker",
    "marker-balanced": "Marker",
    "mineru": "MinerU",
}


def load_scores(root: Path) -> tuple[dict | None, str]:
    """The per-document scores, from results.json (the refresh) or scores.json (before it), and which."""
    for rel in SCORES_PATHS:
        text = read(root, rel)
        if text:
            return json.loads(text), rel
    return None, " or ".join(SCORES_PATHS)


def _tool_ids(scores: dict) -> set[str]:
    tools = scores.get("tools", [])
    ids = set(tools)  # a list of ids (scores.json) or score.py's {id: info}
    for doc in scores.get("documents", []):
        ids.update(doc.get("tools", {}))
    return ids


def fastest_every_format(res: Results, scores: dict | None, path: str = SCORES_PATHS[0]) -> Check:
    """Papyrus has the lowest median seconds in every format family, among the tools with results.

    The medians are over the documents Papyrus and the other tool both converted. A tool that converted
    nothing in a family is named in the evidence, not silently counted as beaten.
    """
    if not scores:
        return False, (
            f"the per-document timings are missing: expected {path} (bench/score.py writes results.json; "
            "the benchmark refresh renamed scores.json to results.json)"
        )
    ids = _tool_ids(scores)
    names = {TOOL_NAMES.get(i, i) for i in ids}
    missing = [t.split()[0] for t in res.tools if t.split()[0] not in names]
    if missing:
        return False, (
            f"{path} has no timings for {', '.join(missing)}, a column of bench/RESULTS.md "
            f"(it has {', '.join(sorted(ids))}): it is stale or partial"
        )
    if "papyrus" not in ids:
        return False, f"{path} has no timings for Papyrus"
    docs: dict[str, list[dict]] = {}
    for doc in scores.get("documents", []):
        if not doc.get("fuzz"):
            docs.setdefault(doc["family"], []).append(doc)

    def timed(doc: dict, tool: str) -> float | None:
        entry = doc.get("tools", {}).get(tool) or {}
        return entry["seconds"] if entry.get("ok") and entry.get("seconds") is not None else None

    slower, notes = [], []
    for family, family_docs in sorted(docs.items()):
        if not any(timed(d, "papyrus") is not None for d in family_docs):
            if any(timed(d, t) is not None for d in family_docs for t in ids if t != "papyrus"):
                slower.append(f"{family}: Papyrus converted none")
            continue
        for tool in sorted(ids - {"papyrus"}):
            both = [(timed(d, "papyrus"), timed(d, tool)) for d in family_docs]
            both = [(p, o) for p, o in both if p is not None and o is not None]
            label = TOOL_NAMES.get(tool, tool)
            if not both:
                if any(timed(d, tool) is not None for d in family_docs):
                    notes.append(f"{label} shares no converted {family} document with Papyrus")
                else:
                    notes.append(f"{label} converted no {family} document")
                continue
            mine = statistics.median(p for p, _ in both)
            theirs = statistics.median(o for _, o in both)
            if theirs < mine:
                slower.append(
                    f"{family}: {label} {theirs:g} s < Papyrus {mine:g} s over {len(both)} shared documents"
                )
    if slower:
        return False, "Papyrus is not the fastest in every format: " + "; ".join(slower)
    evidence = (
        f"{path}: lowest median seconds in all {len(docs)} format families, on documents both tools converted"
    )
    if notes:
        evidence += " (not compared: " + "; ".join(notes) + ")"
    return True, evidence


def laptop_check(text: str, res: Results) -> Check:
    """A claim that says where the run happened must match RESULTS.md's own words."""
    problems = []
    for word in ("laptop", "GitHub Actions", "Apple-silicon"):
        if re.search(word, text, re.I) and not re.search(word, res.intro, re.I):
            problems.append(f"says '{word}' but RESULTS.md's run line does not")
    if problems:
        return False, "; ".join(problems)
    return True, "RESULTS.md's run line"


# ---------------------------------------------------------------------------
# Evidence: limits, plans, defaults, formats
# ---------------------------------------------------------------------------

NAME_UNITS = [
    ("_BYTES", "mb"), ("_PAGES", "pages"), ("_SLIDES", "slides"), ("_SECONDS", "seconds"), ("_HOURS", "hours"),
    ("_MEMBERS", "members"), ("_PER_MINUTE", "requests"), ("_REDIRECTS", "redirects"), ("_ROWS", "rows"),
    ("_COLUMNS", "columns"), ("_ASSETS", "assets"),
]  # fmt: skip


def unit_for_name(name: str) -> str | None:
    for suffix, unit in NAME_UNITS:
        if name.upper().endswith(suffix):
            return unit
    return None


def safe_eval(expr: str) -> float | None:
    if not re.fullmatch(r"[\d\s*+/().]+", expr):
        return None
    try:
        return float(eval(expr, {"__builtins__": {}}))
    except Exception:
        return None


CONST_HINTS = {
    "HOSTED_SECONDS": ("time budget", "budget"),
    "HOSTED_ARCHIVE_MEMBERS": ("archive", "member"),
    "HOSTED_RATE_PER_MINUTE": ("a minute", "per minute", "rate"),
    "LINK_TIMEOUT_SECONDS": ("fetch",),
    "LINK_MAX_REDIRECTS": ("redirect",),
}


def const_domain(name: str) -> str | None:
    if name.startswith(("HOSTED_", "LINK_")):
        return "hosted"
    if name.startswith("CORE_"):
        return "local"
    return None


def ts_constants(text: str, rel: str, facts: Facts) -> dict[str, float]:
    """``export const NAME = <number expression | "label">;`` as facts, and the numbers by name."""
    values: dict[str, float] = {}
    for m in re.finditer(r"^export const (?P<name>[A-Z][A-Z0-9_]*)\s*=\s*(?P<expr>[^;\n]+);", text, re.M):
        name, expr = m.group("name"), m.group("expr").strip()
        unit = unit_for_name(name)
        meta = {"hints": CONST_HINTS.get(name, ()), "domain": const_domain(name)}
        if expr.startswith('"') and expr.endswith('"'):
            label = expr[1:-1]
            found = quantities(label)
            for _raw, v, u in found:
                facts.add(v, u, f"{rel} {name} = {expr}", **meta)
            if not found and unit and re.fullmatch(NUMBER, label):
                facts.add(to_number(label), unit, f"{rel} {name} = {expr}", **meta)
            continue
        resolved = expr
        for other, v in values.items():
            resolved = re.sub(rf"\b{other}\b", repr(v), resolved)
        value = safe_eval(resolved)
        if value is None:
            continue
        values[name] = value
        if unit == "mb":
            facts.add(value / (1024 * 1024), "mb", f"{rel} {name} = {expr}", **meta)
        elif unit:
            facts.add(value, unit, f"{rel} {name} = {expr}", **meta)
    return values


PY_ENV_UNITS = [
    ("BYTES", "mb"), ("PAGES", "pages"), ("SLIDES", "slides"), ("ROWS", "rows"), ("MEMBERS", "members"),
    ("ASSETS", "assets"), ("COLUMNS", "columns"), ("SECONDS", "seconds"),
]  # fmt: skip


FAMILY_STOP = {"and", "digital", "data", "web", "pages", "the"}


def family_hints(family: str) -> tuple[str, ...]:
    """Words that say a sentence is about this format family: ``Spreadsheets (XLSX, CSV, TSV)`` -> spreadsheet, xlsx..."""
    words = re.findall(r"[a-z0-9]+", family.lower())
    return tuple(sorted({w.rstrip("s") if len(w) > 4 else w for w in words if w not in FAMILY_STOP}))


def collect_facts(root: Path, res: Results) -> Facts:
    facts = Facts()

    limits = read(root, "web/lib/limits.ts")
    ts_constants(limits, "web/lib/limits.ts", facts)
    link = read(root, "web/lib/server/convert-link.ts")
    ts_constants(link, "web/lib/server/convert-link.ts", facts)

    plans = read(root, "web/content/plans.json")
    if plans:
        for name, plan in json.loads(plans).items():
            ev = f"web/content/plans.json {name}"
            facts.add(plan["pages_per_month"], "pages", f"{ev}.pages_per_month", domain="dev")
            facts.add(plan["max_file_bytes"] / (1024 * 1024), "mb", f"{ev}.max_file_bytes", domain="dev")
            facts.add(plan["max_pages_per_document"], "pages", f"{ev}.max_pages_per_document", domain="dev")
            facts.add(plan["requests_per_minute"], "requests", f"{ev}.requests_per_minute", domain="dev")
            facts.add(plan["max_keys"], "keys", f"{ev}.max_keys", domain="dev")

    config = read(root, "src/papyrus/config.py")
    for m in re.finditer(r'_int_env\("(?P<env>PAPYRUS_[A-Z_]+)",\s*(?P<expr>[\d\s*]+)\)', config):
        value = safe_eval(m.group("expr"))
        unit = next((u for suffix, u in PY_ENV_UNITS if m.group("env").endswith(suffix)), None)
        if value is None or unit is None:
            continue
        if unit == "mb":
            value /= 1024 * 1024
        facts.add(
            value,
            unit,
            f"src/papyrus/config.py {m.group('env')} default {m.group('expr').strip()}",
            domain="local",
        )

    gate = read(root, "src/papyrus/hosted/gate.py")
    for name in ("UPLOAD_DEADLINE", "BUSY_RETRY_AFTER"):
        m = re.search(rf"^{name}\s*=\s*([\d.]+)", gate, re.M)
        if m:
            facts.add(
                float(m.group(1)),
                "seconds",
                f"src/papyrus/hosted/gate.py {name} = {m.group(1)}",
                ("upload", "arrive") if name == "UPLOAD_DEADLINE" else ("retry", "busy", "wait"),
            )
    store = read(root, "src/papyrus/hosted/store.py")
    m = re.search(r"^SLOTS\s*=\s*\(([^)]*)\)", store, re.M)
    if m:
        n = len([x for x in m.group(1).split(",") if x.strip()])
        facts.add(n, "conversions", f"src/papyrus/hosted/store.py SLOTS ({n} slots)")
    m = re.search(r"ttl:\s*float\s*=\s*([\d.]+)", store)
    if m:
        facts.add(
            float(m.group(1)),
            "seconds",
            f"src/papyrus/hosted/store.py CachedStore ttl = {m.group(1)}",
            ("revo", "remembers", "deleted key"),
        )
    m = re.search(
        r"^RATIO_FLOOR_BYTES\s*=\s*(\d+)\s*\*\s*(\d+)", read(root, "src/papyrus/utils/zipguard.py"), re.M
    )
    if m:
        floor = int(m.group(1)) * int(m.group(2))
        facts.add(
            floor / (1024 * 1024),
            "mb",
            f"src/papyrus/utils/zipguard.py RATIO_FLOOR_BYTES = {floor}",
            ("ratio",),
        )
    m = re.search(r"^WORDS_PER_PAGE\s*=\s*(\d+)", read(root, "src/papyrus/pages.py"), re.M)
    if m:
        facts.add(int(m.group(1)), "words", f"src/papyrus/pages.py WORDS_PER_PAGE = {m.group(1)}")
    m = re.search(
        r"_REQUEST_ID\s*=\s*re\.compile\(r\"[^\"]*\{1,(\d+)\}\"\)", read(root, "src/papyrus/api/main.py")
    )
    if m:
        facts.add(int(m.group(1)), "characters", f"src/papyrus/api/main.py _REQUEST_ID {{1,{m.group(1)}}}")
    for rel in (
        "web/app/api/convert/route.ts",
        "web/app/api/link/[...link]/route.ts",
        "web/app/[...link]/page.tsx",
    ):
        m = re.search(r"export const maxDuration = (\d+)", read(root, rel))
        if m:
            facts.add(
                int(m.group(1)), "seconds", f"{rel} maxDuration = {m.group(1)}", ("window", "serverless")
            )
    for rel in ("deploy/cloudrun.sh", "deploy/cloudrun-api.sh"):
        m = re.search(r"--timeout (\d+)", read(root, rel))
        if m:
            facts.add(
                int(m.group(1)),
                "seconds",
                f"{rel} --timeout {m.group(1)}",
                ("window", "platform", "request limit", "time limit", "timeout"),
            )

    m = re.search(r"DISPLAY_PREFIX_LENGTH\s*=\s*(\d+)", read(root, "src/papyrus/hosted/keys.py"))
    if m:
        facts.add(
            int(m.group(1)), "characters", f"src/papyrus/hosted/keys.py DISPLAY_PREFIX_LENGTH = {m.group(1)}"
        )
    m = re.search(r"export const MAX_NAME_LENGTH = (\d+)", read(root, "web/lib/server/dev.ts"))
    if m:
        facts.add(int(m.group(1)), "characters", f"web/lib/server/dev.ts MAX_NAME_LENGTH = {m.group(1)}")
    m = re.search(r"^\s+chunk_size:\s*int\s*=\s*(\d+)", config, re.M)
    if m:
        facts.add(int(m.group(1)), "characters", f"src/papyrus/config.py chunk_size = {m.group(1)}")

    formats = read(root, "src/papyrus/formats.json")
    if formats:
        for fam in json.loads(formats).get("families", []):
            # A cell may say "Hosted: ... Locally: ..."; a figure outside any marker is local.
            domain = "local"
            for part in re.split(r"\b(Hosted|Locally):", fam.get("limits", "")):
                if part in ("Hosted", "Locally"):
                    domain = "hosted" if part == "Hosted" else "local"
                    continue
                for _raw, v, u in quantities(plain(part)):
                    facts.add(
                        v,
                        u,
                        f'src/papyrus/formats.json "{fam["family"]}" limits ({domain})',
                        hints=family_hints(fam["family"]),
                        domain=domain,
                    )

    documents, pdfs = res.documents(), res.pdfs()
    if documents is not None:
        facts.add(documents, "documents", "bench/RESULTS.md (documents scored)")
    if pdfs is not None:
        facts.add(pdfs, "pdfs", "bench/RESULTS.md (PDFs scored)")
    keys = read(root, "web/lib/keys.ts")
    m = re.search(r"^const DISPLAY_PREFIX_LENGTH = (\d+);", keys, re.M)
    if m:
        facts.add(
            int(m.group(1)), "characters", f"web/lib/keys.ts DISPLAY_PREFIX_LENGTH = {m.group(1)}", ("first",)
        )
    m = re.search(r"input\.filename\.slice\(0, (\d+)\)", read(root, "web/lib/share.ts"))
    if m:
        facts.add(
            int(m.group(1)), "characters", f"web/lib/share.ts filename.slice(0, {m.group(1)})", ("file name",)
        )
    m = re.search(r"^export const SPONSOR_LINE_LIMIT = (\d+);", read(root, "web/lib/sponsors.ts"), re.M)
    if m:
        facts.add(
            int(m.group(1)),
            "characters",
            f"web/lib/sponsors.ts SPONSOR_LINE_LIMIT = {m.group(1)} (usableSponsor drops a line that is not under it)",
            ("one line",),
        )
    m = re.search(r"Number\(process\.env\.PAPYRUS_MAX_UPLOAD_BYTES \?\? (\d+) \* 1024 \* 1024\)", link)
    if m:
        facts.add(
            int(m.group(1)),
            "mb",
            f"web/lib/server/convert-link.ts MAX_BYTES default {m.group(1)} MB",
            ("fetch",),
            "hosted",
        )
    return facts


# ---------------------------------------------------------------------------
# Checking one claim's text
# ---------------------------------------------------------------------------

# Arithmetic the docs show as an example: a sentence that matches is checked by its own rule.
WORKED_EXAMPLES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"1,200-word Word document is 3 pages"), "words_per_page"),
    (re.compile(r"With 4 pages left, a 7-page PDF still converts and bills 4"), "billed_smallest"),
    (re.compile(r"three 20-page PDFs \(60 pages\) are refused"), "zip_pages"),
    (re.compile(r'displays "5%"|\(5%\)'), "percent_format"),
]


def worked_example(kind: str, facts: Facts, root: Path) -> Check:
    if kind == "words_per_page":
        wpp = facts.value_of("words", "WORDS_PER_PAGE")
        if wpp and math.ceil(1200 / wpp) == 3:
            return True, f"arithmetic: ceil(1200 / {wpp:g} words per page) = 3 (src/papyrus/pages.py)"
        return False, "1,200 words is not 3 pages at the engine's words per page"
    if kind in ("billed_smallest", "zip_pages"):
        cap = facts.value_of("pages", "max_pages_per_document")
        if cap is None:
            return False, "web/content/plans.json has no pages-per-document limit"
        if kind == "billed_smallest":
            ok = min(7, cap, 4) == 4
            return ok, f"arithmetic: min(7, {cap:g}, 4) = 4 (plans.json max_pages_per_document)"
        ok = 3 * 20 == 60 and cap < 60
        return ok, f"arithmetic: 3 x 20 = 60 > {cap:g} (plans.json max_pages_per_document)"
    if kind == "percent_format":
        return test_exists(root, "tests/test_parsers.py", "test_xlsx_respects_number_formats")
    return False, "unknown worked example"


def test_exists(root: Path, rel: str, name: str) -> Check:
    if re.search(rf"^def {re.escape(name)}\(", read(root, rel), re.M):
        return True, f"{rel}::{name}"
    return False, f"no test {rel}::{name}"


@dataclass
class Context:
    root: Path
    res: Results
    scores: dict | None
    facts: Facts
    scores_path: str = ""


HOSTED_WORDS = re.compile(
    r"\b(cloud|hosted|demo|this site|the site|serverless|public links?|each link|a link|links?'s?)\b", re.I
)
LOCAL_WORDS = re.compile(
    r"\b(locally|local|papyrus core|your own machine|your machine|self-hosted)\b|PAPYRUS_[A-Z_]+", re.I
)
DEV_WORDS = re.compile(r"\b(papyrus dev|free plan|dashboard|api keys?)\b", re.I)


def classify(text: str, default: str | None = None) -> frozenset[str]:
    """Which product a sentence is about: hosted (Cloud), local (Core), dev. The page's default if it says nothing."""
    found = {
        name
        for name, pattern in (("hosted", HOSTED_WORDS), ("local", LOCAL_WORDS), ("dev", DEV_WORDS))
        if pattern.search(text)
    }
    if not found and default:
        found.add(default)
    return frozenset(found)


def check_text(
    ctx: Context, claim: Claim, text: str, *, skip_quantities: bool = False, default_domain: str | None = None
) -> None:
    """Back every figure and comparative in ``text`` with evidence, or record why it has none."""
    body = plain(text)

    for pattern, kind in WORKED_EXAMPLES:
        if pattern.search(text):
            ok, ev = worked_example(kind, ctx.facts, ctx.root)
            (claim.evidence if ok else claim.problems).append(ev)
            body = pattern.sub("", body)

    # Billing behaviour: a refused or failed request bills 0 pages (tests/hosted/test_metering.py).
    for m in list(re.finditer(r"\bbills? 0 pages?|\bbilled 0\b", body)):
        tests = [
            "test_a_conversion_stopped_by_the_time_budget_is_a_timeout_billed_zero",
            "test_every_billable_endpoint_refuses_a_long_pdf_before_converting",
            "test_a_response_past_the_platform_timeout_bills_0_and_records_a_504",
        ]
        missing = [t for t in tests if not test_exists(ctx.root, "tests/hosted/test_metering.py", t)[0]]
        if missing:
            claim.problems.append("no test " + ", ".join(missing))
        else:
            claim.evidence.append("tests/hosted/test_metering.py: " + ", ".join(tests))
        body = body.replace(m.group(0), "")

    # Comparatives with a rule.
    for m in list(
        re.finditer(
            r"the best text recall of the tools that converted every\s+document \(Marker balanced scores"
            r"\s+(\d+)% on the (\d+)\s+of (\d+) documents it (?:finished|converted)\s+within the\s+time limit\)",
            body,
        )
    ):
        ok, ev = rule_best_text_recall_of_complete(ctx.res, int(m.group(1)), int(m.group(2)), int(m.group(3)))
        (claim.evidence if ok else claim.problems).append(ev)
        body = body.replace(m.group(0), "")
    for m in list(re.finditer(r"(\d+)\s?×\s+faster than (\w+)(?: on PDFs)?", body)):
        ok, ev = rule_times_faster(ctx.res, m.group(2), int(m.group(1)))
        (claim.evidence if ok else claim.problems).append(ev)
        body = body.replace(m.group(0), "")
    for m in list(
        re.finditer(
            r"Docling has the best table-cell recall and is about (\d+)× slower than\s+Papyrus"
            r"\s+(on PDFs|per document on the same machine)",
            body,
        )
    ):
        rule = (
            rule_docling_cells_and_slower
            if m.group(2) == "on PDFs"
            else rule_docling_cells_and_slower_same_machine
        )
        ok, ev = rule(ctx.res, int(m.group(1)))
        (claim.evidence if ok else claim.problems).append(ev)
        body = body.replace(m.group(0), "")
    for pattern, rule in (
        (r"\bfastest on every format\b", lambda: fastest_every_format(ctx.res, ctx.scores, ctx.scores_path)),
        (
            r"\bfastest median time per document of (?:every tool in the benchmark|all tools tested)\b",
            lambda: rule_fastest_median(ctx.res),
        ),
        (r"\bthe best text recall overall\b", lambda: rule_best_text_recall(ctx.res)),
        (
            r"\bMarkItDown is faster on PDFs\b.*?\b0% of PDF headings\b",
            lambda: rule_markitdown_pdf_structure(ctx.res),
        ),
        (
            r"\bMarker and MinerU are PDF-first and do best on the scanned PDF\b",
            lambda: rule_scan_leaders(ctx.res),
        ),
        (r"\bleads on PDF text\b", lambda: rule_pdf_text_leads(ctx.res)),
        (r"\bmatches Docling on PDF headings and on Word\b", lambda: rule_matches_docling(ctx.res)),
        (r"\bKeeps more of a PDF's words than MarkItDown or Docling\b", lambda: rule_more_words(ctx.res)),
        (r"\bFinds every heading in the benchmark's PDFs\b", lambda: rule_pdf_headings_all(ctx.res)),
    ):
        if re.search(pattern, body, re.I | re.S):
            ok, ev = rule()
            (claim.evidence if ok else claim.problems).append(ev)
            body = re.sub(pattern, "", body, flags=re.I | re.S)

    # The run line: "Run 2026-12-05 on an Apple-silicon laptop".
    run = re.search(r"Run (\d{4}-\d{2}-\d{2})", body)
    if run:
        stated = ctx.res.run_date()
        if run.group(1) == stated:
            claim.evidence.append(f"bench/RESULTS.md run date {stated}")
        else:
            claim.problems.append(f"run date {run.group(1)} but bench/RESULTS.md says {stated}")
        ok, ev = laptop_check(body, ctx.res)
        (claim.evidence if ok else claim.problems).append(ev)
        body = body.replace(run.group(0), "")

    for m in COMPARATIVE.finditer(body):
        claim.problems.append(f"comparative '{m.group(0)}' has no rule that checks it against RESULTS.md")
    if skip_quantities:
        return
    domains = classify(text, default_domain)
    for raw, value, unit in quantities(body):
        sources, held = ctx.facts.match(value, unit, body, domains)
        if sources:
            claim.evidence.extend(sources[:2])
            continue
        if held:
            said = ", ".join(sorted(domains)) or "nothing"
            claim.problems.append(
                f"'{raw}' matches a figure for another product ({held[0]}); this sentence is about {said}: "
                "say Papyrus Cloud, Papyrus Core or Papyrus Dev, or cite its own source"
            )
            continue
        known = ctx.facts.values(unit)
        if known:
            claim.problems.append(
                f"'{raw}' disagrees with the sources: {unit} figures are {', '.join(f'{v:g}' for v in known)}"
            )
        else:
            claim.problems.append(f"'{raw}' has no source that states it")


# ---------------------------------------------------------------------------
# Collectors
# ---------------------------------------------------------------------------


def sentences(paragraph: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z*\[`\"(])", paragraph.strip())
    return [p for p in parts if p]


def is_claim_text(text: str) -> bool:
    body = plain(text)
    return bool(
        QUANTITY.search(body)
        or COMPARATIVE.search(body)
        or RUN_LINE.search(body)
        or any(p.search(text) for p, _ in WORKED_EXAMPLES)
    )


def markdown_blocks(text: str):
    """Yield ``(heading, kind, text)`` for each paragraph and table row outside code fences."""
    heading, fence, para = "", False, []

    def flush():
        nonlocal para
        if para:
            yield (heading, "p", " ".join(s.strip() for s in para))
        para = []

    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            yield from flush()
            fence = not fence
            continue
        if fence:
            continue
        if line.startswith("#"):
            yield from flush()
            heading = line.lstrip("#").strip()
        elif line.startswith("|"):
            yield from flush()
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not set("".join(cells)) <= set("-: "):
                yield (heading, "row", " / ".join(c for c in cells if c))
        elif not line.strip():
            yield from flush()
        elif re.match(r"\s*(?:[-*]|\d+\.)\s", line):
            yield from flush()
            para.append(re.sub(r"^\s*(?:[-*]|\d+\.)\s", "", line))
        else:
            para.append(line)
    yield from flush()


def markdown_claims(
    ctx: Context, rel: str, group: str, *, skip_table: Callable[[str], bool] | None = None
) -> list[Claim]:
    claims = []
    for heading, kind, block in markdown_blocks(read(ctx.root, rel)):
        pieces = sentences(block) if kind == "p" else [block]
        for piece in pieces:
            if not is_claim_text(piece):
                continue
            if skip_table and kind == "row" and skip_table(piece):
                continue
            claim = Claim(group, f"{rel}, {heading}" if heading else rel, piece)
            dev_page = rel == "docs/dev.md" or rel.startswith("docs/dev/")
            check_text(ctx, claim, piece, default_domain="dev" if dev_page else None)
            claims.append(claim)
    return claims


def readme_benchmark_claims(ctx: Context) -> list[Claim]:
    """The README's benchmark table, cell by cell against RESULTS.md."""
    lines = read(ctx.root, "README.md").splitlines()
    start = next((i for i, ln in enumerate(lines) if re.match(r"\|\s*\|\s*Papyrus", ln)), None)
    if start is None:
        return []
    header = [c.strip().replace("**", "") for c in lines[start].strip().strip("|").split("|")][1:]
    claims = []
    for ln in lines[start + 2 :]:
        if not ln.startswith("|"):
            break
        cells = [c.strip().replace("**", "") for c in ln.strip().strip("|").split("|")]
        label, mine = cells[0], cells[1:]
        claim = Claim("README", "README.md, Benchmarks", f"{label}: " + " / ".join(mine))
        row = ctx.res.rows.get(norm_label(label))
        if row is None:
            claim.problems.append(f"bench/RESULTS.md has no row '{label}'")
        else:
            for name, cell in zip(header, mine, strict=False):
                col = ctx.res.column(name)
                if col is None or ctx.res.tools[col] != name:
                    claim.problems.append(
                        f"column '{name}' is not in bench/RESULTS.md ({', '.join(ctx.res.tools)})"
                    )
                elif row[col] != cell:
                    claim.problems.append(f"{name}: README says {cell}, bench/RESULTS.md says {row[col]}")
            if not claim.problems:
                claim.evidence.append(f"bench/RESULTS.md row '{norm_label(label)}'")
        claims.append(claim)
    return claims


# -- the homepage ----------------------------------------------------------


def parse_homepage(text: str, constants: dict[str, float]) -> list[dict[str, str]]:
    out = []
    chunks = re.split(r"\{\s*id:", text)[1:]
    for chunk in chunks:
        ident = re.match(r'\s*"([^"]+)"', chunk)
        if not ident:
            continue
        item = {"id": ident.group(1)}
        for key in ("text", "figure", "detail"):
            m = re.search(rf'\b{key}:\s*("(?:[^"\\]|\\.)*"|`[^`]*`)', chunk)
            if m:
                value = m.group(1)[1:-1]
                value = re.sub(
                    r"\$\{(\w+)\}",
                    lambda g: f"{constants[g.group(1)]:g}" if g.group(1) in constants else g.group(0),
                    value,
                )
                item[key] = value.replace('\\"', '"')
        h = re.search(r"\bhref:\s*([^\n]+?),?\s*(?:figure:|detail:|\}|$)", chunk, re.M)
        item["href"] = h.group(1).strip().rstrip(",").strip() if h else ""
        out.append(item)
    return out


def resolve_href(root: Path, href: str) -> Check:
    """A claim's link: the page exists, and so does the anchor."""
    doc = re.match(r'docsPage\("(\w+)"', href)
    if doc:
        rel = f"docs/{doc.group(1)}.md"
        return (True, rel) if rel_exists(root, rel) else (False, f"{rel} does not exist")
    m = re.match(r'"(/[\w-]*)(?:#([\w-]+))?"', href)
    if not m:
        return False, f"cannot read the link {href}"
    route, frag = m.group(1), m.group(2)
    page = f"web/app{route}/page.tsx"
    if not rel_exists(root, page):
        return False, f"{page} does not exist"
    if frag:
        sources = read(root, page) + read(root, "web/lib/privacy.ts") + read(root, "web/lib/plans.ts")
        if not re.search(rf'\bid(?:=|:\s*)\{{?"{re.escape(frag)}"', sources):
            return False, f"{route} has no #{frag}"
    return True, f"{route}{'#' + frag if frag else ''} ({page})"


LLM_IMPORT = re.compile(
    r"^\s*(?:import|from)\s+(?:openai|anthropic|litellm|cohere|transformers|google\.generativeai|vertexai|mistralai|langchain\w*|llama_index)\b",
    re.M,
)


def no_llm_evidence(root: Path) -> Check:
    src = root / "src" / "papyrus"
    if not src.is_dir():
        return False, "src/papyrus is missing"
    hits = []
    for path in sorted(src.rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        if "/integrations/" in rel:
            continue
        if LLM_IMPORT.search(path.read_text(encoding="utf-8", errors="replace")):
            hits.append(rel)
    if hits:
        return False, "imports an LLM SDK: " + ", ".join(hits)
    return (
        True,
        "no LLM SDK is imported under src/papyrus (the optional integrations/ adapters aside); cites in docs/privacy-evidence.md",
    )


def limits_evidence(root: Path) -> Check:
    """The limits table in docs/security.md and the variables config.py reads are the same list."""
    config = read(root, "src/papyrus/config.py")
    read_by_engine = set(re.findall(r'_int_env\(\s*"(PAPYRUS_[A-Z_]+)"', config))
    documented = set(re.findall(r"`(PAPYRUS_MAX_[A-Z_]+)`", read(root, "docs/security.md")))
    if not read_by_engine:
        return False, "src/papyrus/config.py reads no limit from the environment"
    missing = sorted(read_by_engine - documented)
    unread = sorted(documented - read_by_engine)
    if missing or unread:
        return False, f"docs/security.md and config.py disagree (undocumented: {missing}, not read: {unread})"
    return (
        True,
        f"src/papyrus/config.py reads {len(read_by_engine)} limits from PAPYRUS_* variables; docs/security.md lists the same {len(documented)}",
    )


def mcp_tools_evidence(root: Path, claimed: int) -> Check:
    count = len(re.findall(r"@server\.tool\(", read(root, "src/papyrus/mcp/server.py")))
    if count != claimed:
        return False, f"src/papyrus/mcp/server.py registers {count} tools, not {claimed}"
    return True, f"src/papyrus/mcp/server.py registers {count} tools"


def doc_snippet(root: Path, rel: str, snippet: str) -> Check:
    if snippet.lower() in " ".join(read(root, rel).split()).lower():
        return True, f'{rel}: "{snippet}"'
    return False, f'{rel} does not say "{snippet}"'


NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


def homepage_claims(ctx: Context) -> list[Claim]:
    text = read(ctx.root, "web/lib/claims.ts")
    constants = {
        k: v for k, v in ts_constants(read(ctx.root, "web/lib/server/convert-link.ts"), "", Facts()).items()
    }
    claims = []
    res = ctx.res
    for item in parse_homepage(text, constants):
        cid = item["id"]
        full = " ".join(x for x in (item.get("text"), item.get("figure"), item.get("detail")) if x)
        claim = Claim("Homepage", f"web/lib/claims.ts, `{cid}`", item.get("text", ""))
        ok, ev = resolve_href(ctx.root, item["href"])
        (claim.evidence if ok else claim.problems).append(f"links to {ev}" if ok else ev)
        benchmark_ids = {"speed", "pdf-text", "pdf-headings"}
        check_text(ctx, claim, item.get("text", ""))
        if cid == "speed":
            row = res.find_row(r"median seconds per document") or {}
            ok, ev = rule_fastest_median(res)
            (claim.evidence if ok else claim.problems).append(ev)
            if "Papyrus" in row:
                if item.get("figure") != f"{row['Papyrus']} s":
                    claim.problems.append(
                        f"figure {item.get('figure')} but RESULTS.md gives {row['Papyrus']} s"
                    )
                if f"{row['Papyrus']} s" not in full:
                    claim.problems.append(f"detail should say {row['Papyrus']} s for Papyrus")
            ok, ev = laptop_check(full, res)
            (claim.evidence if ok else claim.problems).append(ev)
        elif cid == "pdf-text":
            row = res.find_row(r"pdf \(\d+\) text recall") or {}
            for tool in ("Papyrus", "MarkItDown", "Docling"):
                if tool not in row:
                    claim.problems.append(f"RESULTS.md has no PDF text recall for {tool}")
                elif row[tool] not in full:
                    claim.problems.append(f"{tool} should read {row[tool]}")
            if not claim.problems:
                claim.evidence.append(
                    "bench/RESULTS.md 'PDF text recall' row: " + ", ".join(f"{t} {c}" for t, c in row.items())
                )
        elif cid == "pdf-headings":
            row = res.find_row(r"pdf heading recall") or {}
            if row.get("Papyrus") != item.get("figure"):
                claim.problems.append(f"figure {item.get('figure')} but RESULTS.md says {row.get('Papyrus')}")
            if "found none" in full and first_number(row.get("MarkItDown", "x")) != 0:
                claim.problems.append(f"MarkItDown found {row.get('MarkItDown')}, not none")
            if "found them all" in full and first_number(row.get("Docling", "x")) != 100:
                claim.problems.append(f"Docling found {row.get('Docling')}, not all")
            partial = re.search(r"\((\d+ of \d+) converted\)", row.get("Docling", ""))
            if "found them all" in full and partial and f"{partial.group(1)} PDFs it converted" not in full:
                claim.problems.append(
                    f"Docling converted {partial.group(1)} PDFs: say 'in the {partial.group(1)} PDFs it converted'"
                )
            m = re.search(r"(about )?(\d+) times slower", full)
            secs = pdf_seconds(res) or {}
            if m and not (secs.get("Papyrus") and secs.get("Docling")):
                claim.problems.append(
                    f"'{m.group(0)}' but RESULTS.md has no PDF seconds for Docling and Papyrus"
                )
            elif m:
                ratio = secs["Docling"] / secs["Papyrus"]
                times = round(ratio) if m.group(1) else math.floor(ratio)
                if int(m.group(2)) != times:
                    claim.problems.append(f"'{m.group(0)}' but RESULTS.md gives {ratio:.1f} times")
            ok, ev = rule_pdf_headings_all(res)
            (claim.evidence if ok else claim.problems).append(ev)
            if not claim.problems:
                claim.evidence.append("bench/RESULTS.md 'PDF heading recall' row")
        if cid not in benchmark_ids:
            check_text(ctx, claim, " ".join(x for x in (item.get("figure"), item.get("detail")) if x))
        # Claims that rest on the repo itself, not on a benchmark row.
        if cid == "no-llm":
            ok, ev = no_llm_evidence(ctx.root)
            (claim.evidence if ok else claim.problems).append(ev)
        elif cid == "free":
            ok, ev = doc_snippet(ctx.root, "LICENSE", "Apache License")
            (claim.evidence if ok else claim.problems).append(ev)
            pricing = read(ctx.root, "web/app/pricing/page.tsx")
            cloud_free = re.search(r'id:\s*"plan-cloud"[^}]*price:\s*"Free"', pricing, re.S)
            (claim.evidence if cloud_free else claim.problems).append(
                "web/app/pricing/page.tsx: the Cloud plan's price is Free"
                if cloud_free
                else "/pricing does not list Cloud as Free"
            )
        elif cid == "same-output":
            ok, ev = doc_snippet(ctx.root, "docs/cloud.md", "so the Markdown is identical")
            (claim.evidence if ok else claim.problems).append(ev)
        elif cid == "limits":
            ok, ev = limits_evidence(ctx.root)
            (claim.evidence if ok else claim.problems).append(ev)
        elif cid == "mcp-tools":
            m = re.search(r"\b(" + "|".join(NUMBER_WORDS) + r") tools\b", item.get("text", ""))
            if m:
                ok, ev = mcp_tools_evidence(ctx.root, NUMBER_WORDS[m.group(1)])
                (claim.evidence if ok else claim.problems).append(ev)
            ok, ev = doc_snippet(ctx.root, "docs/mcp.md", "page")
            (claim.evidence if ok else claim.problems).append(ev)
        elif cid == "formats":
            if json.loads(read(ctx.root, "src/papyrus/formats.json") or "{}").get("families"):
                claim.evidence.append("src/papyrus/formats.json: the support matrix behind /formats")
            else:
                claim.problems.append("src/papyrus/formats.json has no families")
        elif cid in ("uploads", "local"):
            ok, ev = doc_snippet(
                ctx.root, "docs/privacy-evidence.md", "uploads" if cid == "uploads" else "local"
            )
            (claim.evidence if ok else claim.problems).append(ev)
        elif cid == "links":
            claim.evidence.append(
                "web/lib/server/convert-link.ts LINK_CACHE_HOURS (the cache TTL the page cites)"
            )
        claims.append(claim)
    return claims


# -- format pages, /pricing, /cloud ----------------------------------------


def ts_line_claims(
    ctx: Context, rel: str, group: str, constants: dict[str, float], default_domain: str | None = None
) -> list[Claim]:
    """Lines of a web source file that state a figure, with ``${CONSTANT}`` filled in."""
    claims = []
    for line in read(ctx.root, rel).splitlines():
        stripped = line.strip()
        if stripped.startswith(("//", "*", "/*", "import ")) or "className" in stripped.split("=")[0]:
            continue
        if "${" in stripped:
            stripped = re.sub(
                r"\$\{(\w+)\}",
                lambda m: f"{constants[m.group(1)]:g}" if m.group(1) in constants else "",
                stripped,
            )
        text = re.sub(r"\$\{[^}]*\}", "", stripped)
        if not QUANTITY.search(plain(text)):
            continue
        claim = Claim(group, rel, text.strip(' ,"`'))
        check_text(ctx, claim, text, default_domain=default_domain)
        claims.append(claim)
    return claims


def format_page_claims(ctx: Context, constants: dict[str, float]) -> list[Claim]:
    rel = "web/lib/format-pages.ts"
    source = read(ctx.root, rel)
    claims = ts_line_claims(ctx, rel, "Format pages", constants, "hosted")
    families = {
        f["family"]
        for f in json.loads(read(ctx.root, "src/papyrus/formats.json") or "{}").get("families", [])
    }
    for m in re.finditer(r'slug: "([\w-]+)",\s*name: "([^"]+)",\s*family: "([^"]+)"(.*?)mode:', source, re.S):
        slug, name, family, rest = m.groups()
        desc = re.search(r'description:\s*"((?:[^"\\]|\\.)*)"', rest, re.S)
        claim = Claim("Format pages", f"/convert/{slug}", desc.group(1) if desc else name)
        if family in families:
            claim.evidence.append(f'src/papyrus/formats.json "{family}"')
        else:
            claim.problems.append(f'formats.json has no family "{family}"')
        sample = re.search(r'sample: "/([^"]+)"', rest)
        if sample and not (
            rel_exists(ctx.root, f"web/public/{sample.group(1)}")
            or rel_exists(ctx.root, "scripts/make_samples.py")
        ):
            claim.problems.append(f"sample {sample.group(1)} is not made")
        if desc and re.search(r"\bno LLM\b", desc.group(1)):
            ok, ev = no_llm_evidence(ctx.root)
            (claim.evidence if ok else claim.problems).append(ev)
        if desc:
            check_text(ctx, claim, desc.group(1), default_domain="hosted")
        claims.append(claim)
    return claims


def plan_claims(ctx: Context) -> list[Claim]:
    """/pricing and /cloud: the figures behind the cards, against the constants that hold them."""
    claims = []
    plans = json.loads(read(ctx.root, "web/content/plans.json") or "{}")
    dev_limits = read(ctx.root, "docs/dev/limits.md")
    for name, plan in plans.items():
        figures = [
            (
                f"{plan['pages_per_month']:,} pages a month",
                "pages_per_month",
                f"{plan['pages_per_month']:,} pages",
            ),
            (
                f"{plan['max_file_bytes'] // (1024 * 1024)} MB per file",
                "max_file_bytes",
                f"{plan['max_file_bytes'] // (1024 * 1024)} MB",
            ),
            (
                f"{plan['max_pages_per_document']} pages per document",
                "max_pages_per_document",
                f"{plan['max_pages_per_document']} pages",
            ),
            (
                f"{plan['requests_per_minute']} requests a minute",
                "requests_per_minute",
                f"{plan['requests_per_minute']} requests",
            ),
            (f"up to {plan['max_keys']} keys", "max_keys", f"{plan['max_keys']} active keys"),
        ]
        for text, field_name, in_doc in figures:
            claim = Claim("/pricing", "web/lib/plans.ts, /pricing", f"Papyrus Dev {name} plan: {text}")
            claim.evidence.append(f"web/content/plans.json {name}.{field_name}")
            if in_doc in dev_limits or in_doc.replace(" active", "") in dev_limits:
                claim.evidence.append(f"docs/dev/limits.md states {in_doc}")
            else:
                claim.problems.append(f"docs/dev/limits.md does not state {in_doc}")
            claims.append(claim)
    cloud_doc = read(ctx.root, "docs/cloud.md")
    limits = read(ctx.root, "web/lib/limits.ts")
    file_label = re.search(r'HOSTED_FILE_LABEL = "([^"]+)"', limits)
    pages = re.search(r"HOSTED_PDF_PAGES = (\d+)", limits)
    claim = Claim(
        "/cloud",
        "web/lib/limits.ts, /cloud",
        "Papyrus Cloud takes files up to its file limit and converts a PDF's first pages only",
    )
    if file_label and pages:
        claim.evidence.append(
            f"web/lib/limits.ts HOSTED_FILE_LABEL = {file_label.group(1)}, HOSTED_PDF_PAGES = {pages.group(1)}"
        )
        for needle in (file_label.group(1), f"{pages.group(1)} pages"):
            if needle not in cloud_doc:
                claim.problems.append(f"docs/cloud.md does not state {needle}")
    else:
        claim.problems.append("web/lib/limits.ts does not define the hosted limits")
    claims.append(claim)
    return claims


# ---------------------------------------------------------------------------
# /privacy, /sponsor and /security
# ---------------------------------------------------------------------------


def _cites(cell: str) -> list[str]:
    """The ``path:lines`` and bare-path cites in an evidence cell, as written."""
    out = re.findall(r"`([^\s`():,]+\.[A-Za-z0-9]+:\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*)`", cell)
    out += [
        m for m in re.findall(r"`([^\s`():,]+\.(?:ts|tsx|py|sh|sql|ya?ml|md|json))`", cell) if m not in out
    ]
    return out


def _privacy_checker(root: Path):
    spec = importlib.util.spec_from_file_location(
        "check_privacy_evidence", Path(__file__).resolve().parent / "check_privacy_evidence.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def privacy_rows(root: Path) -> list[tuple[int, str, str]]:
    """``(line, statement, evidence)`` for each /privacy row of docs/privacy-evidence.md (the /terms facts are not /privacy)."""
    rows = []
    for number, line in enumerate(read(root, "docs/privacy-evidence.md").splitlines(), start=1):
        if line.startswith("## /terms"):
            break
        cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
        if len(cells) == 2 and not set(line) <= set("|-: ") and not line.startswith("| Statement"):
            rows.append((number, cells[0].strip(), cells[1].strip()))
    return rows


#: A /privacy sentence with a figure, and the evidence row that states the same thing.
PRIVACY_FIGURE_ROWS = (
    (r"\b24 hours\b", "A converted public link is treated as fresh for 24 hours"),
    (r"\b60 characters\b", "A share link carries its excerpt"),
    (r"\b13 characters\b", "Papyrus Dev account: API keys, hashed"),
    (r"\b60 seconds\b", "Papyrus Dev account deletion"),
)


def privacy_claims(ctx: Context, constants: dict[str, float]) -> list[Claim]:
    """/privacy: each row of docs/privacy-evidence.md (cites verified by its own checker), then the page's figures."""
    claims: list[Claim] = []
    rows = privacy_rows(ctx.root)
    if not rows:
        return claims
    bad: dict[int, list[str]] = {}
    for problem in _privacy_checker(ctx.root).check(ctx.root / "docs/privacy-evidence.md", ctx.root):
        m = re.match(r"[^:]+:(\d+):", problem)
        bad.setdefault(int(m.group(1)) if m else 0, []).append(problem)
    for number, statement, evidence in rows:
        claim = Claim("/privacy", f"web/lib/privacy.ts, docs/privacy-evidence.md line {number}", statement)
        cites = _cites(evidence)
        if not cites:
            continue  # a statement about a platform (no file here to cite): reported, not ledgered
        claim.evidence.append(
            "docs/privacy-evidence.md cites (each resolved by scripts/check_privacy_evidence.py): "
            + ", ".join(cites[:4])
            + (" ..." if len(cites) > 4 else "")
        )
        claim.problems.extend(bad.get(number, []))
        claims.append(claim)

    source = read(ctx.root, "web/lib/privacy.ts")
    start = source.find("export const PRIVACY_SECTIONS")
    end = source.find("export const TERMS_SECTIONS")
    if start < 0 or end < 0:
        return claims
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|`([^`]*)`', source[start:end]):
        raw = (m.group(1) or m.group(2) or "").replace('\\"', '"')
        if " " not in raw:
            continue
        text = re.sub(
            r"\$\{(\w+)\}", lambda k: f"{constants[k.group(1)]:g}" if k.group(1) in constants else "", raw
        )
        text = re.sub(r"\$\{[^}]*\}", "", text)
        for piece in sentences(text):
            if not is_claim_text(piece):
                continue
            claim = Claim("/privacy", "web/lib/privacy.ts", piece)
            check_text(ctx, claim, piece, default_domain="hosted")
            row = next((label for pattern, label in PRIVACY_FIGURE_ROWS if re.search(pattern, piece)), None)
            found = next((r for r in rows if row and r[1].startswith(row)), None)
            if found:
                claim.evidence.append(f"docs/privacy-evidence.md line {found[0]}: {found[1][:70]}")
            else:
                claim.problems.append("no row of docs/privacy-evidence.md states this figure")
            claims.append(claim)
    return claims


def _has(root: Path, rel: str, *snippets: str) -> Check:
    text = read(root, rel)
    if not text:
        return False, f"{rel} is missing"
    absent = [s for s in snippets if s not in text]
    if absent:
        return False, f"{rel} does not contain {', '.join(repr(s) for s in absent)}"
    return True, f"{rel}: " + ", ".join(repr(s) for s in snippets)


def _never_mentions(root: Path, rels: tuple[str, ...], word: str) -> Check:
    hits = []
    for rel in rels:
        base = root / rel
        for path in [base] if base.is_file() else sorted(base.rglob("*")) if base.is_dir() else []:
            if (
                path.is_file()
                and path.suffix in {".py", ".ts", ".tsx"}
                and word in path.read_text(encoding="utf-8", errors="replace").lower()
            ):
                hits.append(path.relative_to(root).as_posix())
    if hits:
        return False, f"mentions '{word}': {', '.join(hits)}"
    return True, f"no mention of '{word}' under {', '.join(rels)}"


def sponsor_claims(ctx: Context) -> list[Claim]:
    """/sponsor: the page's promises, each against the component, list or test that keeps it."""
    root = ctx.root
    if not read(root, "web/app/sponsor/page.tsx"):
        return []
    page = "web/app/sponsor/page.tsx"
    sponsors, component = "web/lib/sponsors.ts", "web/components/Sponsors.tsx"
    items: list[tuple[str, list[Check]]] = [
        (
            'A slot is marked Sponsored and links with rel="sponsored".',
            [
                _has(
                    root,
                    component,
                    'rel="sponsored noopener"',
                    '<span className="sponsor-label">Sponsored</span>',
                )
            ],
        ),
        (
            "The tools index shows a strip across the top, and tool pages one sponsor per category.",
            [
                _has(root, "web/app/tools/page.tsx", "<SponsorStrip />"),
                _has(root, "web/app/tools/[slug]/page.tsx", "<SponsorSlot category={tool.category} />"),
                _has(root, sponsors, "export const SLOTS: Partial<Record<ToolCategory, Sponsor>>"),
            ],
        ),
        (
            "Link results show a slot under the converted text of a shared link.",
            [_has(root, "web/components/LinkResult.tsx", "<LinkSponsorSlot />")],
        ),
        (
            "Format pages show a slot under the converter.",
            [_has(root, "web/app/convert/[format]/page.tsx", "<FormatSponsorSlot slug={page.slug} />")],
        ),
        (
            "The README carries a line about the sponsor slot.",
            [_has(root, "README.md", "**Sponsors.**", "sponsor slot")],
        ),
        (
            "A sponsor never appears in converted Markdown, in MCP responses or in the API.",
            [
                _never_mentions(root, ("src/papyrus", "web/app/api", "web/lib/package.ts"), "sponsor"),
                _has(root, "web/lib/sponsors.test.ts", "never include a document-parsing competitor"),
            ],
        ),
        (
            "Products that convert or parse documents are not sold a slot.",
            [
                _has(root, sponsors, "export const EXCLUDED_SPONSORS", '"Docling"', '"MarkItDown"'),
                _has(root, "web/lib/sponsors.test.ts", "never include a document-parsing competitor"),
            ],
        ),
        (
            "Every slot carries UTM tags.",
            [
                _has(root, sponsors, '"utm_source"', '"utm_medium"', '"utm_campaign"'),
                _has(root, component, "sponsorHref(sponsor, slot)"),
                _has(root, "web/lib/sponsors.test.ts", "adds UTM tags"),
            ],
        ),
        (
            "A slot is a name and one line, with no images, scripts or tracking pixels.",
            [
                _has(root, component, '<span className="sponsor-name">', '<span className="sponsor-line">'),
                _has(
                    root, sponsors, "export const SPONSOR_LINE_LIMIT = 90;", "export function usableSponsor"
                ),
                _has(root, "web/lib/sponsors.test.ts", "drops a line at or over the limit"),
                _never_mentions(root, ("web/components/Sponsors.tsx",), "<img"),
                _never_mentions(root, ("web/components/Sponsors.tsx",), "<script"),
                _never_mentions(root, ("web/components/Sponsors.tsx",), "next/image"),
            ],
        ),
        (
            "The block of reach figures is hidden until real figures exist.",
            [
                _has(root, page, "SPONSOR_STATS.length > 0 &&"),
                _has(root, sponsors, "export const SPONSOR_STATS: { label: string; value: string }[] = [];"),
            ],
        ),
        (
            "The price shows the deployment's weekly price, or says it is on request.",
            [
                _has(root, page, "Price on request", "SPONSOR_WEEKLY_PRICE"),
                _has(root, sponsors, "NEXT_PUBLIC_SPONSOR_WEEKLY_PRICE"),
            ],
        ),
        (
            "Papyrus is free and open source.",
            [
                _has(root, "LICENSE", "Apache License"),
                _has(root, "web/lib/privacy.ts", "licensed under Apache-2.0"),
            ],
        ),
    ]
    claims = []
    for text, checks in items:
        claim = Claim("/sponsor", page, text)
        for ok, ev in checks:
            (claim.evidence if ok else claim.problems).append(ev)
        claims.append(claim)
    # The one figure: "under 90 characters".
    line = "A name and one line in your words, under 90 characters."
    if "under 90 characters" in read(root, page):
        claim = Claim("/sponsor", page, line)
        check_text(ctx, claim, line)
        claims.append(claim)
    return claims


def _ts_values(text: str) -> dict[str, float | str]:
    """``export const NAME = <number | "label">;`` by name, numbers evaluated."""
    out: dict[str, float | str] = {}
    for m in re.finditer(r"^export const ([A-Z][A-Z0-9_]*)\s*=\s*([^;\n]+);", text, re.M):
        name, expr = m.group(1), m.group(2).strip()
        if expr.startswith('"') and expr.endswith('"'):
            out[name] = expr[1:-1]
            continue
        for other, v in out.items():
            if isinstance(v, float):
                expr = re.sub(rf"\b{other}\b", repr(v), expr)
        value = safe_eval(expr)
        if value is not None:
            out[name] = value
    return out


def _cell_value(cell: str, values: dict[str, float | str]) -> str | None:
    """A cell of /security's limits table as the text a visitor reads, or None if it cannot be resolved."""
    cell = cell.strip()
    if cell.startswith('"') and cell.endswith('"'):
        return cell[1:-1]
    m = re.fullmatch(r"String\((\w+)\)", cell)
    if m and isinstance(values.get(m.group(1)), float):
        return f"{values[m.group(1)]:g}"
    if cell.startswith("`") and cell.endswith("`"):

        def fill(k: re.Match[str]) -> str:
            v = values.get(k.group(1))
            return f"{v:g}" if isinstance(v, float) else str(v)

        return re.sub(r"\$\{(\w+)\}", fill, cell[1:-1])
    if isinstance(values.get(cell), str):
        return str(values[cell])
    return None


def _as_number(text: str) -> float | None:
    """What a limit reads as: "50 MB" bytes, "2,000", "200 to 1", "40 seconds"; none and off are 0."""
    t = text.strip().lower()
    if t in ("none", "off"):
        return 0.0
    m = re.fullmatch(r"(\d[\d,]*(?:\.\d+)?)\s*(mb|gb|kb|seconds?|to 1)?", t)
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    return n * {"mb": 1024**2, "gb": 1024**3, "kb": 1024}.get(m.group(2) or "", 1)


def security_claims(ctx: Context, constants: dict[str, float]) -> list[Claim]:
    """/security: each row of the limits table against config.py and deploy/cloudrun.sh, and the link fetch's figures."""
    root = ctx.root
    page_rel = "web/app/security/page.tsx"
    page = read(root, page_rel)
    if not page:
        return []
    values = _ts_values(read(root, "web/lib/limits.ts"))
    config = read(root, "src/papyrus/config.py")
    defaults = {
        m.group(1): safe_eval(m.group(2))
        for m in re.finditer(
            r'_int_env\(\s*"(PAPYRUS_[A-Z_]+)",\s*([\d\s*_]+)\)', config.replace("_000", "000")
        )
    }
    recursion = re.search(r"max_recursion_depth: int = (\d+)", config)
    rate = re.search(
        r'os\.environ\.get\("PAPYRUS_RATE_LIMIT_PER_MINUTE",\s*"(\d+)"\)',
        read(root, "src/papyrus/api/main.py"),
    )
    if rate:
        defaults["PAPYRUS_RATE_LIMIT_PER_MINUTE"] = float(rate.group(1))
    env_match = re.search(r'--set-env-vars\s+"([^"]+)"', read(root, "deploy/cloudrun.sh"))
    cloud_env = dict(p.split("=", 1) for p in env_match.group(1).split(",")) if env_match else {}

    claims: list[Claim] = []
    table = re.search(r"const LIMITS[^=]*=\s*\[(.*?)\n\];", page, re.S)
    listed: set[str] = set()
    for line in (table.group(1) if table else "").splitlines():
        cell = r'(?:"[^"]*"|`[^`]*`|[\w]+(?:\(\w+\))?)'
        m = re.match(rf'\s*\["([^"]+)",\s*"([^"]+)",\s*({cell}),\s*({cell})\],?\s*$', line)
        if not m:
            continue
        key, label, core_cell, hosted_cell = m.groups()
        core, hosted = _cell_value(core_cell, values), _cell_value(hosted_cell, values)
        claim = Claim("/security", page_rel, f"{label}: Papyrus Core default {core}, hosted demo {hosted}")
        if key.startswith("PAPYRUS_"):
            listed.add(key)
            default = defaults.get(key)
            if default is None:
                claim.problems.append(f"the engine reads no {key}")
            else:
                expected_core = default
                if _as_number(core or "") != expected_core:
                    claim.problems.append(f"Core default is {expected_core:g}, the page says {core}")
                else:
                    claim.evidence.append(f"src/papyrus/config.py {key} default {default:g}")
                if key in cloud_env:
                    expected_hosted = float(cloud_env[key])
                    if _as_number(hosted or "") != expected_hosted:
                        claim.problems.append(
                            f"deploy/cloudrun.sh sets {key}={cloud_env[key]}, the page says {hosted}"
                        )
                    else:
                        claim.evidence.append(f"deploy/cloudrun.sh sets {key}={cloud_env[key]}")
                elif _as_number(hosted or "") != default:
                    claim.problems.append(
                        f"deploy/cloudrun.sh does not set {key}, so the hosted value is the default {default:g}, not {hosted}"
                    )
                else:
                    claim.evidence.append(f"deploy/cloudrun.sh does not set {key}, so the default applies")
        elif key == "(fixed)":
            depth = float(recursion.group(1)) if recursion else None
            if depth is not None and _as_number(core or "") == depth == _as_number(hosted or ""):
                claim.evidence.append(f"src/papyrus/config.py max_recursion_depth = {recursion.group(1)}")
            else:
                claim.problems.append("src/papyrus/config.py max_recursion_depth differs from the page")
        claims.append(claim)

    absent = sorted(set(defaults) - listed)
    census = Claim(
        "/security", page_rel, "The limits table lists every limit the engine reads from its environment"
    )
    if absent:
        census.problems.append(f"not in the table: {', '.join(absent)}")
    else:
        census.evidence.append(
            f"src/papyrus/config.py and src/papyrus/api/main.py read {len(defaults)} limit variables; the table lists all of them"
        )
    claims.append(census)

    fetch = re.search(r"const FETCH[^=]*=\s*\[(.*?)\n\];", page, re.S)
    for m in re.finditer(r'\["([^"]+)",\s*"([^"]*)"\]', fetch.group(1) if fetch else ""):
        lead, text = m.groups()
        if is_claim_text(text):
            claim = Claim("/security", page_rel, f"{lead}. {text}")
            check_text(ctx, claim, text, default_domain="hosted")
            if "25 MB" in text:
                ok, ev = _has(
                    root, "web/lib/server/convert-link.ts", "25 * 1024 * 1024", "maxBytes: MAX_BYTES"
                )
                (claim.evidence if ok else claim.problems).append(ev)
            claims.append(claim)
    claims += markdown_claims(ctx, "web/content/SECURITY.md", "/security")
    return claims


# ---------------------------------------------------------------------------
# Collect, render, check
# ---------------------------------------------------------------------------


#: Source files the ledger reads. A missing one fails the check: a collection must never shrink silently.
SOURCE_FILES = (
    "README.md",
    "web/lib/claims.ts",
    "web/lib/format-pages.ts",
    "web/lib/limits.ts",
    "web/lib/plans.ts",
    "web/content/plans.json",
    "web/app/pricing/page.tsx",
    "web/app/cloud/page.tsx",
    "bench/RESULTS.md",
    "src/papyrus/formats.json",
    "web/lib/privacy.ts",
    "web/app/sponsor/page.tsx",
    "web/app/security/page.tsx",
    "docs/privacy-evidence.md",
)

#: Homepage claims that must be collected (the benchmark and repo-backed ones). Others are read from claims.ts.
REQUIRED_HOMEPAGE_IDS = ("speed", "pdf-text", "pdf-headings", "no-llm", "limits", "mcp-tools")

#: Each ledger group, and what it must yield at least one claim from.
REQUIRED_GROUPS = (
    "Homepage", "README", "Format pages", "/pricing", "/cloud", "/privacy", "/sponsor", "/security", "Docs",
)  # fmt: skip


def collection_problems(root: Path, claims: list[Claim]) -> list[str]:
    """Reasons the collection itself is incomplete: a missing source, a lost claim, an empty group."""
    problems = [f"source file {rel} is missing" for rel in SOURCE_FILES if not rel_exists(root, rel)]
    if not (root / "docs").is_dir():
        problems.append("docs/ is missing")
    declared = re.findall(r'\bid:\s*"([\w-]+)"', read(root, "web/lib/claims.ts"))
    parsed = [c.where.split("`")[1] for c in claims if c.where.startswith("web/lib/claims.ts, `")]
    if sorted(declared) != sorted(parsed):
        lost = sorted(set(declared) - set(parsed))
        problems.append(
            f"web/lib/claims.ts declares {len(declared)} claims but {len(parsed)} were collected (lost: {lost})"
        )
    for needed in REQUIRED_HOMEPAGE_IDS:
        if needed not in parsed:
            problems.append(f"homepage claim '{needed}' was not collected from web/lib/claims.ts")
    for group in REQUIRED_GROUPS:
        if not any(c.group == group for c in claims):
            problems.append(f"no claims were collected for {group}")
    if not any(c.where == "README.md, Benchmarks" and c.text.split(":")[0] for c in claims):
        problems.append("the README's benchmark table yielded no claims")
    return problems


def collect(root: Path = ROOT) -> list[Claim]:
    results_text = read(root, "bench/RESULTS.md")
    if not results_text:
        raise SystemExit("bench/RESULTS.md is missing: nothing to check benchmark claims against")
    res = parse_results(results_text)
    scores, scores_path = load_scores(root)
    ctx = Context(root, res, scores, collect_facts(root, res), scores_path)
    constants = ts_constants(read(root, "web/lib/limits.ts"), "", Facts())
    constants.update(ts_constants(read(root, "web/lib/server/convert-link.ts"), "", Facts()))

    claims = homepage_claims(ctx)
    claims += readme_benchmark_claims(ctx)

    def in_benchmark_table(row: str) -> bool:
        return bool(norm_label(row.split(" / ")[0]) in res.rows)

    claims += markdown_claims(ctx, "README.md", "README", skip_table=in_benchmark_table)
    claims += format_page_claims(ctx, constants)
    claims += plan_claims(ctx)
    claims += ts_line_claims(ctx, "web/lib/plans.ts", "/pricing", constants, "dev")
    claims += ts_line_claims(ctx, "web/app/pricing/page.tsx", "/pricing", constants)
    claims += ts_line_claims(ctx, "web/app/cloud/page.tsx", "/cloud", constants, "hosted")
    claims += privacy_claims(ctx, constants)
    claims += sponsor_claims(ctx)
    claims += security_claims(ctx, constants)
    docs = sorted(
        p.relative_to(root).as_posix()
        for pattern in ("docs/*.md", "docs/guides/*.md", "docs/dev/*.md")
        for p in root.glob(pattern)
        if p.relative_to(root).as_posix() not in (LEDGER, "docs/privacy-evidence.md")
    )
    for rel in docs:
        claims += markdown_claims(ctx, rel, "Docs")

    drift = read(root, "web/content/RESULTS.md")
    if drift and drift != results_text:
        bad = Claim(
            "Homepage", "web/content/RESULTS.md", "The site's copy of RESULTS.md equals bench/RESULTS.md"
        )
        bad.problems.append(
            "web/content/RESULTS.md differs from bench/RESULTS.md: run scripts/sync_web_content.py"
        )
        claims.append(bad)

    for problem in collection_problems(root, claims):
        broken = Claim("Collection", "scripts/claims_check.py", "The ledger collected every claim source")
        broken.problems.append(problem)
        claims.append(broken)
    return claims


GROUPS = [
    ("Homepage", "Homepage claims, from the page's claims list (web/lib/claims.ts)."),
    ("README", "The README's figures and comparisons."),
    ("Format pages", "The /convert/[format] pages."),
    ("/pricing", "Plans and figures on /pricing."),
    ("/cloud", "Papyrus Cloud's limits."),
    ("/privacy", "What /privacy says, row by row of docs/privacy-evidence.md, and its figures."),
    ("/sponsor", "What /sponsor promises, each against the component, list or test that keeps it."),
    (
        "/security",
        "The limits table on /security against the engine's defaults and Cloud Run's settings, and the link fetch's figures.",
    ),
    ("Docs", "Figures in the docs pages."),
    ("Collection", "The checker's own collection. This section appears only when a source went missing."),
]


def cell(text: str, limit: int = 240) -> str:
    text = " ".join(text.split()).replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def render(claims: list[Claim]) -> str:
    bad = sum(not c.checked for c in claims)
    out = [
        "# Claims ledger",
        "",
        "Every public factual claim Papyrus makes, with the evidence behind it.",
        "",
        "A claim is a sentence or table row with a figure or a comparison, taken from the homepage,",
        "the README, the format pages, the pricing and Cloud pages and these docs. Each is paired",
        "with its evidence: a row of the benchmark's RESULTS.md, a limit in the code, a plan, an",
        "entry in the format matrix, a test, or a line of another page.",
        "",
        "CI checks this page on every change. It fails when a claim has no evidence, when a figure",
        "disagrees with its source, or when this page is out of date. Benchmark figures are read",
        "from bench/RESULTS.md each time, so a new benchmark run flags every claim it changes.",
        "",
        "This page is generated by `scripts/claims_check.py --write`; edit the claims, not this page.",
        "",
        f"Checked: {len(claims) - bad} of {len(claims)} claims have evidence and agree with it.",
    ]
    for group, blurb in GROUPS:
        rows = [c for c in claims if c.group == group]
        if not rows:
            continue
        out += [
            "",
            f"## {group}",
            "",
            blurb,
            "",
            "| Claim | Where | Evidence | Checked |",
            "| --- | --- | --- | --- |",
        ]
        for c in rows:
            seen: list[str] = []
            for e in c.evidence:
                if e not in seen:
                    seen.append(e)
            evidence = "; ".join(seen) if seen else "none"
            if c.problems:
                evidence += " | PROBLEM: " + "; ".join(c.problems)
            out.append(
                f"| {cell(c.text)} | {cell(c.where, 120)} | {cell(evidence, 600)} | {'yes' if c.checked else 'no'} |"
            )
    out += [
        "",
        "## Read next",
        "",
        "- [Security](security.md) — the limits behind many of these figures, and how to report a problem.",
        "- [Formats](formats.md) — the format matrix the format claims are checked against.",
    ]
    return "\n".join(out) + "\n"


def run(root: Path, write: bool) -> int:
    claims = collect(root)
    page = render(claims)
    failed = [c for c in claims if not c.checked]
    for c in failed:
        reason = "; ".join(c.problems) if c.problems else "no evidence"
        print(f"UNBACKED  {c.where}: {c.text[:110]}\n          {reason}", file=sys.stderr)
    if write:
        (root / LEDGER).parent.mkdir(parents=True, exist_ok=True)
        (root / LEDGER).write_text(page, encoding="utf-8")
        print(f"wrote {LEDGER}: {len(claims)} claims, {len(failed)} without evidence")
    elif read(root, LEDGER) != page:
        print(f"{LEDGER} is out of date: run python scripts/claims_check.py --write", file=sys.stderr)
        return 1
    if failed:
        print(f"{len(failed)} of {len(claims)} claims have no evidence or disagree with it", file=sys.stderr)
        return 1
    if not write:
        print(f"claims ok: {len(claims)} claims, all with evidence")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true", help=f"regenerate {LEDGER}")
    parser.add_argument(
        "--root", type=Path, default=ROOT, help="the repository root (tests use a synthetic tree)"
    )
    args = parser.parse_args(argv)
    return run(args.root, args.write)


if __name__ == "__main__":
    sys.exit(main())
