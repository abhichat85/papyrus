"""Plain text, Markdown and source code."""

from __future__ import annotations

import re

from papyrus.config import ConvertOptions
from papyrus.detect import CODE_LANGS, Detection
from papyrus.errors import UnsupportedFormatError
from papyrus.ir import Block, Document, ListItem, code, heading, list_block, paragraph, raw
from papyrus.parsers.base import BaseParser
from papyrus.utils.sanitize import sanitize_markdown
from papyrus.utils.text import clean, decode, looks_like_heading

# `(\S.*|)` rather than `(.*)`: the item text cannot start with whitespace,
# so `\s+` and the capture never compete for the same characters and a
# failing match backtracks linearly.
_BULLET = re.compile(r"^\s*[-*•·‣▪◦]\s+(\S.*|)$")
_ORDERED = re.compile(r"^\s*(\d+)[.)]\s+(\S.*|)$")
_SETEXT = re.compile(r"^\s*(=|-){3,}\s*$")


def text_to_blocks(text: str, *, detect_headings: bool = True, keep_lines: bool = False) -> list[Block]:
    """Turn a wall of plain text into structured blocks.

    Shared by the text parser, the PDF fallback path and OCR output, so
    unstructured sources all get the same treatment. Paragraphs split on
    blank lines; with `keep_lines`, a paragraph's single newlines are kept
    as line breaks (a plain-text file means them), otherwise they are joined
    (PDF and OCR lines are where the page happened to wrap).
    """
    blocks: list[Block] = []
    paragraphs = re.split(r"\n\s*\n", text)

    for chunk in paragraphs:
        lines = [line.rstrip() for line in chunk.split("\n") if line.strip()]
        if not lines:
            continue

        # A run of bullets becomes one list block.
        if all(_BULLET.match(line) for line in lines):
            items = [ListItem(_BULLET.match(line).group(1).strip()) for line in lines]
            blocks.append(list_block(items, ordered=False))
            continue
        if all(_ORDERED.match(line) for line in lines):
            items = [ListItem(_ORDERED.match(line).group(2).strip()) for line in lines]
            blocks.append(list_block(items, ordered=True))
            continue

        # Setext-style underlined title.
        if len(lines) == 2 and _SETEXT.match(lines[1]):
            level = 1 if lines[1].strip().startswith("=") else 2
            blocks.append(heading(lines[0], level))
            continue

        if detect_headings and len(lines) == 1 and looks_like_heading(lines[0]):
            blocks.append(heading(lines[0], 2))
            continue

        if keep_lines and len(lines) > 1:
            blocks.append(paragraph("\n".join(lines), line_breaks=True))
        else:
            blocks.append(paragraph(" ".join(lines)))

    return blocks


class TextParser(BaseParser):
    """Catch-all: plain text, logs, subtitles, unknown text-ish files.

    A binary file no other parser claimed is refused, not read: its
    printable runs are stray characters, not a conversion.
    """

    formats = ("text", "unknown")
    label = "Plain text"
    priority = 900

    def supports(self, detection: Detection) -> bool:
        # The registry places this last, so it accepts whatever is left.
        return True

    def parse(self, data: bytes, filename: str, detection: Detection, options: ConvertOptions) -> Document:
        doc = self.new_document(data, filename, detection)

        if detection.format == "binary":
            raise UnsupportedFormatError(
                f"'{filename}' is a binary file, not a format Papyrus reads "
                "(no known file signature or extension). See `papyrus formats` for what it converts."
            )
        text = clean(decode(data))

        if not text:
            doc.warn("File contained no extractable text.")
            return doc

        ext = detection.extension
        if ext == ".log":
            # One event per line: a log is read as it was written.
            raw_text = decode(data).replace("\r\n", "\n").replace("\r", "\n")
            body = _CONTROL.sub("", raw_text).rstrip()
            doc.metadata["lines"] = body.count("\n") + 1
            doc.add(code(body, "text"))
            return doc
        if ext in (".srt", ".vtt"):
            cues = _subtitle_cues(text)
            if cues:
                doc.metadata["cues"] = len(cues)
                doc.extend(paragraph("\n".join(cue), line_breaks=True) for cue in cues)
                return doc

        # reStructuredText wraps prose freely; other plain text means its newlines.
        keep = ext != ".rst"
        doc.extend(text_to_blocks(text, detect_headings=options.detect_headings, keep_lines=keep))
        _lift_title(doc)
        return doc


class MarkdownParser(BaseParser):
    """Markdown in, Markdown out — passed through, minus active HTML.

    Re-parsing Markdown into the IR and re-rendering it would silently drop
    anything the IR does not model (footnotes, HTML, MDX components). For a
    format that is already the target, passing it through is the correct
    answer. `sanitize_markdown` removes script-like elements, event-handler
    attributes and script URLs, and leaves everything else as written.
    """

    formats = ("markdown",)
    label = "Markdown"
    priority = 20

    def parse(self, data: bytes, filename: str, detection: Detection, options: ConvertOptions) -> Document:
        doc = self.new_document(data, filename, detection)
        text = decode(data).replace("\r\n", "\n").strip()

        body, front = _split_frontmatter(text)
        if front:
            doc.metadata["source_frontmatter"] = front

        # The title is recorded as metadata only. `passthrough` tells the
        # renderer not to re-emit it as a heading — the body already has
        # whatever headings the author wrote.
        if isinstance(front.get("title"), str):
            doc.title = front["title"]
        else:
            heading_match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
            if heading_match:
                doc.title = heading_match.group(1).strip()

        doc.metadata["passthrough"] = True
        if body:
            doc.add(raw(sanitize_markdown(body)))
        else:
            doc.warn("Markdown file was empty.")
        return doc


class CodeParser(BaseParser):
    """Source and config files become a single fenced block with a language."""

    formats = ("code",)
    label = "Source code"
    priority = 30

    def parse(self, data: bytes, filename: str, detection: Detection, options: ConvertOptions) -> Document:
        doc = self.new_document(data, filename, detection)
        text = decode(data).replace("\r\n", "\n")
        lang = detection.lang or CODE_LANGS.get(detection.extension, "")

        doc.metadata["language"] = lang or "text"
        doc.metadata["lines"] = text.count("\n") + 1 if text else 0
        doc.title = filename.rsplit("/", 1)[-1]

        if text.strip():
            doc.add(code(text, lang))
        else:
            doc.warn("Source file was empty.")
        return doc


# ── helpers ──────────────────────────────────────────────────────────


def _split_frontmatter(text: str) -> tuple[str, dict]:
    if not text.startswith("---\n"):
        return text, {}
    end = text.find("\n---", 4)
    if end == -1:
        return text, {}
    block, body = text[4:end], text[end + 4 :].lstrip("\n")
    try:
        import yaml

        parsed = yaml.safe_load(block)
        return body, parsed if isinstance(parsed, dict) else {}
    except Exception:
        return body, {}


def _lift_title(doc: Document) -> None:
    """If the document opens with a heading, that is the real title."""
    if doc.blocks and doc.blocks[0].type == "heading":
        doc.title = str(doc.blocks[0].content)
        doc.blocks.pop(0)


# ── subtitles ────────────────────────────────────────────────────────

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# `-->` between two timestamps; WebVTT may add cue settings after the second.
_TIMING = re.compile(r"^\s*(\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{1,3}\s+-->\s+(\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{1,3}")
_VTT_VOICE = re.compile(r"<v(?:\.[\w.-]{1,40})?\s+(\S[^<>\n]{0,99})>")
_VTT_TAG = re.compile(r"<[^<>\n]{0,200}>")


def _subtitle_cues(text: str) -> list[list[str]]:
    """SRT or WebVTT cues as [timing, text lines...]; [] if there are none.

    The SRT counter, the WebVTT header, cue identifiers, NOTE, STYLE and
    REGION blocks and cue settings are dropped; a `<v Speaker>` voice tag
    becomes `Speaker: `, and other inline tags are removed.
    """
    cues: list[list[str]] = []
    for chunk in re.split(r"\n\s*\n", text):
        lines = [line.strip() for line in chunk.split("\n") if line.strip()]
        timing_at = next((i for i, line in enumerate(lines) if _TIMING.match(line)), None)
        if timing_at is None:
            continue  # the WEBVTT header, a NOTE/STYLE/REGION block, or stray text
        match = _TIMING.match(lines[timing_at])
        timing = match.group(0).strip() if match else lines[timing_at]
        body = []
        for line in lines[timing_at + 1 :]:
            line = _VTT_TAG.sub("", _VTT_VOICE.sub(r"\1: ", line)).strip()
            if line:
                body.append(line)
        if body:
            cues.append([timing, *body])
    return cues
