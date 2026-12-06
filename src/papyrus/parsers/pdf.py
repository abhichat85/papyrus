"""PDF via PyMuPDF.

PDF has no notion of a heading, a paragraph or a list — it has glyphs at
coordinates. Everything structural in the output of this parser is
inferred, in this order:

1. the embedded outline (TOC), when the author left one — always trusted;
2. font size relative to the document's body size, ranked into levels;
3. line shape (numbering, casing, length) as a last resort.

Tables are located geometrically first and their regions are then excluded
from the text pass, so a table's cells never also appear as loose
paragraphs. Running headers and footers that repeat across most pages are
detected and dropped — they are page furniture, and repeating them once
per page is the single biggest source of noise when a model reads a
converted PDF. Only lines in the top or bottom tenth of a page, in a font
no bigger than body text, can be furniture, and no page is emptied by it,
so templated pages ("Page 3 heading" on every page) keep their text.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from papyrus.config import ConvertOptions
from papyrus.detect import Detection
from papyrus.errors import ParseError
from papyrus.ir import (
    Asset,
    Block,
    Document,
    ListItem,
    heading,
    image,
    list_block,
    page_break,
    paragraph,
    table,
)
from papyrus.parsers import ocr_notes
from papyrus.parsers.base import BaseParser
from papyrus.utils.deadline import expired, mark_stopped
from papyrus.utils.tables import split_header, trim
from papyrus.utils.text import clean, looks_like_heading

# `(\S.*|[^\S\n])` matches what `(.+)` did after a greedy `\s+`, without the two
# competing for the same whitespace (which backtracked quadratically).
_BULLET_LINE = re.compile(r"^\s*[-*•·‣▪◦●○]\s+(\S.*|[^\S\n])$")
_NUMBER_LINE = re.compile(r"^\s*(\d{1,2})[.)]\s+(\S.*|[^\S\n])$")
# The optional "/ N" group owns its leading whitespace, so no two adjacent
# `\s*` share a run of spaces.
_PAGE_NUMBER = re.compile(r"^\s*(?:page\s+)?\d+(?:\s*/\s*\d+)?\s*$", re.IGNORECASE)


class PDFParser(BaseParser):
    formats = ("pdf",)
    label = "PDF"
    priority = 10

    def parse(self, data: bytes, filename: str, detection: Detection, options: ConvertOptions) -> Document:
        import pymupdf

        _quiet_pymupdf(pymupdf)
        doc = self.new_document(data, filename, detection)
        try:
            pdf = pymupdf.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise ParseError(f"Could not open PDF: {exc}") from exc

        try:
            if pdf.needs_pass:
                raise ParseError("PDF is password-protected.")

            doc.metadata.update(_metadata(pdf))
            if doc.metadata.get("title"):
                doc.title = doc.metadata["title"]

            limits = options.limits
            total = pdf.page_count
            pages = min(total, limits.max_pdf_pages)
            if pages < total:
                doc.warn(f"PDF has {total} pages; stopped at {pages}.")
                doc.metadata["truncated"] = True
            doc.metadata["pages"] = pages

            outline = _outline_index(pdf)
            page_data = []
            for i in range(pages):
                # Always read at least one page, so a budget that is already
                # spent still yields something to show.
                if page_data and expired():
                    doc.warn(
                        f"Converted the first {len(page_data)} of {total} pages; "
                        f"the time limit of {limits.max_seconds} s was reached."
                    )
                    mark_stopped()
                    break
                page_data.append(_read_page(pdf[i], i + 1, options, doc))
            pages = len(page_data)
            doc.metadata["pages"] = pages

            body_size = _body_font_size(page_data)
            size_levels = _heading_levels(page_data, body_size)
            furniture = _repeated_furniture(page_data, pages, body_size)
            removed: set[str] = set()
            empty_pages = 0

            for page in page_data:
                lines = _page_lines(page, furniture, removed)
                if not lines and not page["tables"]:
                    empty_pages += 1

                if options.keep_page_breaks:
                    doc.add(page_break(page["number"]))

                doc.extend(
                    _blocks_for_page(
                        lines,
                        page["tables"],
                        page["number"],
                        outline,
                        size_levels,
                        body_size,
                        options,
                    )
                )
                for asset in page["assets"]:
                    doc.assets.append(asset)
                    doc.add(
                        image(
                            f"Page {page['number']} image",
                            f"{options.asset_dir}/{asset.filename}",
                            asset.asset_id,
                            page=page["number"],
                        )
                    )

            # Bare page numbers generalise to "#" and are dropped anyway;
            # listing them as removed running text is noise.
            reported = sorted(f for f in removed if f.strip("# ").strip())
            if reported:
                doc.metadata["removed_running_text"] = reported

            if not options.ocr and empty_pages and empty_pages >= max(1, pages // 2):
                doc.warn(
                    f"{empty_pages} of {pages} pages had no extractable text — "
                    f"this looks like a scanned PDF. {ocr_notes.RUN_LOCALLY}"
                )
        finally:
            pdf.close()

        if not any(b.type not in ("page_break",) for b in doc.blocks):
            doc.warn("PDF contained no extractable text.")
        return doc


_quieted = False


def _quiet_pymupdf(pymupdf: Any) -> None:
    """Route MuPDF's chatter into logging instead of stdout.

    `find_tables` prints an advisory on every call. Papyrus writes Markdown
    to stdout, so library chatter there would corrupt piped output.
    """
    global _quieted
    if _quieted:
        return
    import logging
    from contextlib import suppress

    with suppress(Exception):
        pymupdf.set_messages(
            pylogging=True,
            pylogging_name="papyrus.pymupdf",
            pylogging_level=logging.DEBUG,
        )
    with suppress(Exception):
        # `find_tables` prints a layout-package advisory straight to stdout,
        # bypassing the message system above.
        pymupdf.no_recommend_layout()
    _quieted = True


# ── page reading ─────────────────────────────────────────────────────


def _read_page(page: Any, number: int, options: ConvertOptions, doc: Document) -> dict[str, Any]:
    tables, table_boxes = _extract_tables(page, doc)
    lines, table_seq = _extract_lines(page, number, table_boxes)
    tables = [(table_seq[i], block) for i, (_, block) in enumerate(tables)]
    assets = _extract_images(page, number, options, doc) if options.images != "omit" else []
    if not lines and not tables and options.ocr:
        text = _ocr_page(page, doc)
        if text:
            lines = [
                {"text": t, "size": 0.0, "bold": False, "y": i, "x": 0.0, "page": number, "seq": i}
                for i, t in enumerate(text.splitlines())
                if t.strip()
            ]
    rect = getattr(page, "rect", None)
    height = float(rect.height) if rect is not None else 0.0
    return {"number": number, "lines": lines, "tables": tables, "assets": assets, "height": height}


def _extract_tables(page: Any, doc: Document) -> tuple[list[tuple[float, Block]], list[Any]]:
    """Return (top_y, block) pairs so tables can be placed in reading order."""
    blocks: list[tuple[float, Block]] = []
    boxes: list[Any] = []
    try:
        found = page.find_tables()
    except Exception as exc:  # table finding is best-effort
        doc.warn(f"Table detection unavailable on page {page.number + 1}: {exc}")
        return blocks, boxes

    for candidate in getattr(found, "tables", []):
        try:
            rows = [[clean(c or "") for c in row] for row in candidate.extract()]
        except Exception:
            continue
        rows = trim(_unstack_rows(rows))
        # Two cells in a line is a layout artefact, not a table.
        if len(rows) < 2 or len(rows[0]) < 2:
            continue
        # A form's layout grid can be detected as one huge table whose cells
        # miss much of the text inside it; using it would drop that text, since
        # the box is excluded from the text pass. Read such a box as text.
        try:
            inside = page.get_text("text", clip=candidate.bbox)
            box = candidate.bbox
            share = ((box[2] - box[0]) * (box[3] - box[1])) / max(1.0, page.rect.width * page.rect.height)
        except Exception:
            inside, share = "", 0.0
        if not _keep_table(inside, rows, share):
            continue
        header, body = split_header(rows, _pdf_header_hint(candidate, rows))
        blocks.append((float(candidate.bbox[1]), table(body, header=header, page=page.number + 1)))
        boxes.append(candidate.bbox)
    return blocks, boxes


# A word hyphenated across a line break: rejoined only when the next line
# starts lowercase, so "COVID-" / "19" and "Anglo-" / "Saxon" stay as set.
_LINE_HYPHEN = re.compile(r"(\w)-\n([a-z])")


def _keep_table(inside: str, rows: list[list[str]], page_share: float) -> bool:
    """Whether a detected table should stand in for the text in its box.

    Rejected only when it looks like a form's layout grid rather than a
    table: it covers most of the page and its cells miss a fifth or more
    of the words inside it (IRS Form 1040: 86% of the page, 55% kept). A
    real table with awkward headers (FOMC projections: 25% of the page,
    63% kept) stays a table.
    """
    from collections import Counter

    if page_share < 0.6:
        return True
    words = Counter(re.findall(r"\w+", inside.lower()))
    total = sum(words.values())
    if total < 20:
        return True
    kept = Counter(re.findall(r"\w+", " ".join(cell for row in rows for cell in row).lower()))
    return sum((words & kept).values()) / total >= 0.8


_NUMERIC_LINE = re.compile(r"^[\s\d.,%±+\-−×·()$€£]+$")


def _unstack_rows(rows: list[list[str]]) -> list[list[str]]:
    """Split rows whose cells hold several stacked rows back apart.

    Borderless tables have no rules between rows, so the table finder
    returns one row per visual group with each cell's lines stacked:
    ``["Vinyals\\nPetrov", "88.3\\n90.4"]``. A row is split only when the
    evidence is strong: every filled cell has the same number of lines,
    and at least one of them is all numbers. Two wrapped prose cells,
    which happen to share a line count, stay as they are.
    """
    out: list[list[str]] = []
    for row in rows:
        stacks = [cell.split("\n") if cell else [] for cell in row]
        filled = [s for s in stacks if s]
        heights = {len(s) for s in filled}
        numeric = any(all(_NUMERIC_LINE.match(line) for line in s) for s in filled)
        if len(filled) >= 2 and len(heights) == 1 and heights != {1} and numeric:
            height = heights.pop()
            out.extend([s[i].strip() if s else "" for s in stacks] for i in range(height))
        else:
            out.append(row)
    return out


def _pdf_header_hint(candidate: Any, rows: list[list[str]]) -> bool | None:
    """PyMuPDF's table finder reports the header row it detected."""
    try:
        header = candidate.header
        names = [clean(n or "") for n in (header.names or [])]
        if names and not header.external:
            # `external` means the header sits outside the table body, in
            # which case row 0 is real data.
            return [n.strip() for n in names] == [c.strip() for c in rows[0]]
        if header.external:
            return False
    except Exception:
        pass
    return None


def _extract_lines(
    page: Any, number: int, table_boxes: list[Any]
) -> tuple[list[dict[str, Any]], list[float]]:
    """Text lines in reading order, with the font metrics heading inference needs.

    Returns the lines and, for each table box, its position in the same
    reading order, so a table is emitted where a reader would meet it —
    which on a two-column page is not where its y coordinate alone says.
    """
    try:
        data = page.get_text("dict")
    except Exception:
        return [], [float(i) for i in range(len(table_boxes))]

    width = float(page.rect.width) if getattr(page, "rect", None) is not None else 612.0
    text_blocks = [
        part
        for b in data.get("blocks", [])
        if b.get("type") == 0 and not _inside(b.get("bbox"), table_boxes)
        for part in _split_across_gutter(b, width / 2)
    ]
    # Table boxes take part in the ordering as stand-ins for the tables.
    items: list[tuple[str, Any, tuple[float, float, float, float]]] = [
        ("text", b, tuple(float(v) for v in b["bbox"])) for b in text_blocks
    ] + [("table", i, tuple(float(v) for v in box)) for i, box in enumerate(table_boxes)]

    lines: list[dict[str, Any]] = []
    table_seq = [float(i) for i in range(len(table_boxes))]
    seq = 0
    for kind, item, _bbox in _reading_order(items, width):
        if kind == "table":
            table_seq[item] = seq
            seq += 1
            continue
        for line in sorted(item.get("lines", []), key=lambda ln: (ln["bbox"][1], ln["bbox"][0])):
            raw = line.get("spans", [])
            spans = [s for s in raw if (s.get("text") or "").strip()]
            if not spans:
                continue
            text = clean(_join_spans(raw))
            if not text:
                continue
            sizes = [float(s.get("size", 0)) for s in spans]
            bbox = line.get("bbox", (0, 0, 0, 0))
            lines.append(
                {
                    "text": text,
                    "size": round(max(sizes), 1),
                    "bold": any(_is_bold(s) for s in spans),
                    "y": round(float(bbox[1]), 1),
                    "x": round(float(bbox[0]), 1),
                    "page": number,
                    "height": float(bbox[3]) - float(bbox[1]),
                    "seq": seq,
                }
            )
            seq += 1
    return lines, table_seq


def _split_across_gutter(block: dict[str, Any], mid: float) -> list[dict[str, Any]]:
    """Split a block whose lines sit in two columns into one block per column.

    PDF text extraction sometimes groups side-by-side column lines into a
    single block. When every line is clearly on one side of the gutter and
    both sides have lines, the block is really two.
    """
    lines = block.get("lines", [])
    left = [ln for ln in lines if float(ln["bbox"][2]) <= mid + 8]
    right = [ln for ln in lines if float(ln["bbox"][0]) >= mid - 8]
    if not left or not right or len(left) + len(right) != len(lines):
        return [block]

    def part(group: list[dict[str, Any]]) -> dict[str, Any]:
        boxes = [ln["bbox"] for ln in group]
        bbox = (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )
        return {**block, "lines": group, "bbox": bbox}

    return [part(left), part(right)]


def _join_spans(spans: list[dict[str, Any]]) -> str:
    """A line's text from all of its spans, spaces included.

    Many PDFs set each space as its own span, and some set no space at all,
    only a gap between words. Both must come out as a space.
    """
    out = ""
    previous: dict[str, Any] | None = None
    for span in spans:
        text = span.get("text") or ""
        if previous is not None and out and text and not out[-1].isspace() and not text[0].isspace():
            gap = float(span.get("bbox", (0, 0, 0, 0))[0]) - float(previous.get("bbox", (0, 0, 0, 0))[2])
            if gap > 0.2 * float(span.get("size", 10) or 10):
                out += " "
        out += text
        previous = span
    return out


def _reading_order(items: list[Any], width: float) -> list[Any]:
    """Order a page's blocks the way a reader takes them.

    Top to bottom, except on a two-column page, where each run of column
    blocks is read left column first, then right. A block spanning both
    columns (a title, a wide figure, a full-width table) closes the run.
    """
    by_y = sorted(items, key=lambda it: (round(it[2][1], 1), it[2][0]))
    mid = width / 2

    def side(bbox: tuple[float, float, float, float]) -> str:
        if bbox[2] <= mid + 8:
            return "left"
        if bbox[0] >= mid - 8:
            return "right"
        return "span"

    sides = [side(it[2]) for it in by_y]
    if sides.count("left") < 2 or sides.count("right") < 2:
        return by_y

    ordered: list[Any] = []
    left: list[Any] = []
    right: list[Any] = []
    for item, where in zip(by_y, sides, strict=True):
        if where == "span":
            ordered += left + right + [item]
            left, right = [], []
        elif where == "left":
            left.append(item)
        else:
            right.append(item)
    return ordered + left + right


def _is_bold(span: dict[str, Any]) -> bool:
    bold_flag = 2**4  # PyMuPDF span flag for a bold face
    return bool(int(span.get("flags", 0)) & bold_flag) or "bold" in (span.get("font") or "").lower()


def _inside(bbox: Any, boxes: list[Any]) -> bool:
    if not bbox or not boxes:
        return False
    x0, y0, x1, y1 = bbox
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return any(box[0] - 2 <= cx <= box[2] + 2 and box[1] - 2 <= cy <= box[3] + 2 for box in boxes)


def _extract_images(page: Any, number: int, options: ConvertOptions, doc: Document) -> list[Asset]:

    limits = options.limits
    assets: list[Asset] = []
    try:
        entries = page.get_images(full=True)
    except Exception:
        return assets

    for xref, *_ in entries:
        if len(doc.assets) + len(assets) >= limits.max_assets:
            break
        try:
            raw = page.parent.extract_image(xref)
        except Exception:
            continue
        # Skip spacer and bullet glyphs — they carry no document content.
        if (raw.get("width") or 0) < 32 or (raw.get("height") or 0) < 32:
            continue
        blob = raw.get("image") or b""
        if len(blob) < limits.min_asset_bytes:
            continue
        ext = raw.get("ext", "png")
        asset_id = f"img-{len(doc.assets) + len(assets) + 1:03d}"
        assets.append(
            Asset(
                asset_id,
                f"{asset_id}-page{number}.{ext}",
                f"image/{'jpeg' if ext == 'jpg' else ext}",
                blob,
                raw.get("width"),
                raw.get("height"),
            )
        )
    return assets


def _ocr_page(page: Any, doc: Document) -> str:
    """OCR a page image. Requires Tesseract; degrades to a warning."""
    if ocr_notes.UNAVAILABLE in doc.warnings:
        return ""  # already said once for this document
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        doc.warn(ocr_notes.UNAVAILABLE)
        return ""
    try:
        import io as _io

        import pytesseract

        pix = page.get_pixmap(dpi=200)
        img = Image.open(_io.BytesIO(pix.tobytes("png")))
        return clean(pytesseract.image_to_string(img))
    except Exception as exc:
        if ocr_notes.tesseract_missing(exc):
            doc.warn(ocr_notes.UNAVAILABLE)
            return ""
        doc.warn(f"OCR failed on page {page.number + 1}: {exc}")
        return ""


# ── structure inference ──────────────────────────────────────────────


def _metadata(pdf: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    raw = pdf.metadata or {}
    for key in ("title", "author", "subject", "keywords", "creator", "producer"):
        value = (raw.get(key) or "").strip()
        if value:
            out[key] = clean(value)
    for key, target in (("creationDate", "created"), ("modDate", "modified")):
        value = (raw.get(key) or "").strip()
        if value:
            out[target] = _pdf_date(value)
    return out


def _pdf_date(value: str) -> str:
    match = re.match(r"D:(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?(\d{2})?", value)
    if not match:
        return value
    y, m, d, hh, mm, ss = (match.group(i) or "00" for i in range(1, 7))
    return f"{y}-{m}-{d}T{hh}:{mm}:{ss}"


def _outline_index(pdf: Any) -> dict[tuple[int, str], int]:
    """(page, normalised title) → heading level, from the PDF's own TOC."""
    index: dict[tuple[int, str], int] = {}
    try:
        toc = pdf.get_toc()
    except Exception:
        return index
    for level, title, page in toc or []:
        key = (int(page), _norm(title))
        if key[1]:
            index[key] = max(1, min(6, int(level)))
    return index


def _outline_key(text: str) -> str:
    """Letters and digits only: "2.2 Training Dataset" and "2.2" + "Training
    Dataset" on separate lines compare equal, whatever the punctuation."""
    return " ".join(re.findall(r"\w+", clean(text).lower()))


def _merge_outline_lines(
    lines: list[dict[str, Any]], number: int, outline: dict[tuple[int, str], int]
) -> list[dict[str, Any]]:
    """Join up to three consecutive lines that together spell a bookmark.

    A PDF's own outline (its bookmarks) is the strongest heading signal it
    has, but headings are often set across lines: the section number on
    one, the title on the next, or a long title wrapped. A matched run
    becomes one line carrying the bookmark's level.
    """
    wanted = {_outline_key(title): level for (page, title), level in outline.items() if page == number}
    if not wanted:
        return lines
    out: list[dict[str, Any]] = []
    i = 0
    while i < len(lines):
        matched = False
        for span in (3, 2, 1):
            run = lines[i : i + span]
            if len(run) < span:
                continue
            key = _outline_key(" ".join(line["text"] for line in run))
            if key in wanted:
                merged = dict(run[0])
                merged["text"] = clean(" ".join(line["text"] for line in run))
                merged["outline_level"] = wanted.pop(key)
                out.append(merged)
                i += span
                matched = True
                break
        if not matched:
            out.append(lines[i])
            i += 1
    return out


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", clean(text)).strip().lower()


def _body_font_size(pages: list[dict[str, Any]]) -> float:
    """The most common font size, weighted by characters — the body text."""
    counter: Counter[float] = Counter()
    for page in pages:
        for line in page["lines"]:
            counter[line["size"]] += max(1, len(line["text"]))
    return counter.most_common(1)[0][0] if counter else 0.0


def _heading_levels(pages: list[dict[str, Any]], body: float) -> dict[float, int]:
    """Rank the font sizes above body text into heading levels 1..4."""
    if not body:
        return {}
    counter: Counter[float] = Counter()
    for page in pages:
        for line in page["lines"]:
            if line["size"] > body * 1.12:
                counter[line["size"]] += 1
    # Ignore sizes used once or twice — usually a stray pull-quote.
    sizes = sorted((s for s, n in counter.items() if n >= 1), reverse=True)
    return {size: min(level, 4) for level, size in enumerate(sizes[:4], start=1)}


# A running header or footer sits in the top or bottom tenth of the page.
_MARGIN_BAND = 0.10


def _in_margin(line: dict[str, Any], page_height: float) -> bool:
    """Is the line in the top or bottom band of its page?

    OCR lines carry no geometry (no `height`); they are judged by text alone.
    """
    if "height" not in line or page_height <= 0:
        return True
    top = line["y"]
    bottom = top + line["height"]
    return top < page_height * _MARGIN_BAND or bottom > page_height * (1 - _MARGIN_BAND)


def _furniture_candidate(line: dict[str, Any], page_height: float, body: float) -> bool:
    """Could this line be page furniture? Only in a margin band, and never
    in a heading-sized font: a page's own heading is not a running header,
    even when every page's heading differs only by a number."""
    if not _in_margin(line, page_height):
        return False
    return not (body and line["size"] > body * 1.12)


def _repeated_furniture(pages: list[dict[str, Any]], total: int, body: float = 0.0) -> set[str]:
    """Lines repeated in the top or bottom band of most pages = header/footer."""
    if total < 2:
        return set()
    counter: Counter[str] = Counter()
    for page in pages:
        lines = page["lines"]
        if not lines:
            continue
        candidates = lines[:2] + lines[-2:]
        seen: set[str] = set()
        for line in candidates:
            if not _furniture_candidate(line, page.get("height", 0.0), body):
                continue
            key = _norm(line["text"])
            if key and len(key) < 120:
                seen.add(_generalise(key))
        counter.update(seen)
    # On a short document the line has to appear on every page; on a long
    # one, most pages is enough (front matter often lacks the header).
    threshold = total if total < 4 else max(3, int(total * 0.6))
    return {text for text, count in counter.items() if count >= threshold}


def _generalise(text: str) -> str:
    """Collapse page numbers so 'Report | 3' and 'Report | 4' match."""
    return re.sub(r"\d+", "#", text)


def _keep(line: dict[str, Any], furniture: set[str], page_height: float = 0.0) -> bool:
    text = line["text"].strip()
    if not text:
        return False
    if _PAGE_NUMBER.match(text):
        return False
    if not _in_margin(line, page_height):
        return True
    return _generalise(_norm(text)) not in furniture


def _page_lines(page: dict[str, Any], furniture: set[str], removed: set[str]) -> list[dict[str, Any]]:
    """The page's lines minus its running header, footer and page number.

    A page is never emptied by furniture removal: if every line on it
    matches, those lines are its text (a cover or a one-line page), not
    furniture. Matches actually removed are added to `removed`.
    """
    height = page.get("height", 0.0)
    kept = [ln for ln in page["lines"] if _keep(ln, furniture, height)]
    if not kept and furniture:
        kept = [ln for ln in page["lines"] if _keep(ln, set(), height)]
    keys = {_generalise(_norm(ln["text"])) for ln in kept}
    for line in page["lines"]:
        key = _generalise(_norm(line["text"]))
        if key in furniture and key not in keys:
            removed.add(key)
    return kept


def _blocks_for_page(
    lines: list[dict[str, Any]],
    tables: list[tuple[float, Block]],
    number: int,
    outline: dict[tuple[int, str], int],
    size_levels: dict[float, int],
    body_size: float,
    options: ConvertOptions,
) -> list[Block]:
    blocks: list[Block] = []
    buffer: list[str] = []
    bullets: list[ListItem] = []
    ordered = False
    pending_tables = sorted(tables, key=lambda pair: pair[0])
    lines = _merge_outline_lines(lines, number, outline)

    def flush_text() -> None:
        if buffer:
            # "representa-" / "tion" across a line break is one word.
            text = _LINE_HYPHEN.sub(r"\1\2", "\n".join(buffer)).replace("\n", " ")
            blocks.append(paragraph(text, page=number))
            buffer.clear()

    def flush_list() -> None:
        nonlocal bullets
        if bullets:
            blocks.append(list_block(bullets, ordered=ordered, page=number))
            bullets = []

    def emit_tables_above(position: float) -> None:
        """Place any table that comes before this line in reading order.

        Text and tables are extracted in two separate passes, so without
        this the table would be appended after the whole page — landing
        under the section that follows it rather than inside its own.
        """
        while pending_tables and pending_tables[0][0] <= position:
            flush_text()
            flush_list()
            blocks.append(pending_tables.pop(0)[1])

    for line in lines:
        text = line["text"]
        emit_tables_above(line.get("seq", line["y"]))

        # A bookmarked heading is a heading, even when it starts "2." like a list item.
        if line.get("outline_level"):
            flush_text()
            flush_list()
            blocks.append(heading(text, line["outline_level"], page=number))
            continue

        bullet = _BULLET_LINE.match(text)
        number_match = _NUMBER_LINE.match(text)
        if bullet or (number_match and not looks_like_heading(text)):
            flush_text()
            is_ordered = bullet is None
            if bullets and is_ordered != ordered:
                flush_list()
            ordered = is_ordered
            bullets.append(ListItem((bullet or number_match).group((bullet and 1) or 2).strip()))
            continue

        level = _level_for(line, number, outline, size_levels, body_size, options)
        if level is not None:
            flush_text()
            flush_list()
            blocks.append(heading(text, level, page=number))
            continue

        flush_list()
        # A line ending mid-sentence continues the same paragraph.
        buffer.append(text)
        if text.endswith((".", "!", "?", ":", ";", '"', "”")):
            flush_text()

    flush_text()
    flush_list()
    blocks.extend(block for _, block in pending_tables)
    return blocks


def _level_for(
    line: dict[str, Any],
    number: int,
    outline: dict[tuple[int, str], int],
    size_levels: dict[float, int],
    body_size: float,
    options: ConvertOptions,
) -> int | None:
    key = (number, _norm(line["text"]))
    if key in outline:
        return outline[key]
    if not options.detect_headings:
        return None
    size = line["size"]
    if size in size_levels and size > body_size * 1.12:
        return size_levels[size]
    if line["bold"] and size >= body_size and looks_like_heading(line["text"], max_words=10):
        return 3
    return None
