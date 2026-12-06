"""Neutralise active content in the Markdown Papyrus emits.

Papyrus output is Markdown, and Markdown may carry raw HTML. Two kinds of
text reach the output:

- **Document text** (paragraphs, headings, cells, list items). It is text,
  never markup, so :func:`escape_text` backslash-escapes every ``<`` that
  could open a tag, comment or autolink. A document that *says*
  ``<script>`` keeps saying it, and a Markdown renderer shows it as text.
- **Markdown passed through** (``.md`` files, notebook Markdown cells and
  outputs). It is the author's own Markdown, inline HTML included, so it is
  kept — minus active content. :func:`sanitize_markdown` removes
  ``<script>``, ``<style>``, ``<iframe>``, ``<object>``, ``<embed>``,
  ``<frame>``, ``<frameset>`` and ``<applet>`` elements with their content,
  drops ``on*=`` event-handler attributes and attributes whose value carries
  a ``javascript:``, ``vbscript:``, ``livescript:`` or non-image ``data:``
  URL, and points such Markdown link, image and reference targets at ``#``.
  Benign HTML (``<br>``, ``<sub>``, ``<details>``, tables) and fenced code
  blocks are left exactly as written.

This is defence in depth, not an HTML sanitiser for a browser. Anyone who
renders Papyrus output as HTML should still run it through their own
sanitiser (DOMPurify, bleach, nh3, …).

How the passthrough sanitiser stays safe without a full CommonMark parser:
every region it cannot classify exactly is treated the stricter way. A line
that might open an HTML block switches the rest of its paragraph to HTML
rules (no code-span protection); a ``<`` that does not begin a complete tag
is turned into ``&lt;``; a ``<`` inside a kept tag becomes ``&lt;``, so the
tag cannot be read as two; inline code is protected only where nothing else
could have claimed its backticks. Every regex here is linear: quantifiers
are possessive and no two compete for the same characters.
"""

from __future__ import annotations

import bisect
import html
import re

# ── URLs ─────────────────────────────────────────────────────────────

_SCRIPT_SCHEMES = ("javascript:", "vbscript:", "livescript:")
_SAFE_DATA = ("data:image/png", "data:image/jpeg", "data:image/jpg", "data:image/gif", "data:image/webp")
_SAFE_DATA += ("data:image/avif", "data:image/bmp")
_STRIP = re.compile(r"[\x00-\x20\x7f]+")
_MD_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")


def _normalise(value: str, *, markdown: bool = False) -> str:
    """The URL a browser would act on: entities and escapes decoded, no whitespace."""
    if markdown:
        value = _MD_ESCAPE.sub(r"\1", value)
    value = html.unescape(value)
    return _STRIP.sub("", value).lower()


def _unsafe_normalised(value: str) -> bool:
    if value.startswith(_SCRIPT_SCHEMES):
        return True
    return value.startswith("data:") and not value.startswith(_SAFE_DATA)


def is_safe_url(url: str) -> bool:
    """False for script URLs (``javascript:`` and kin) and non-image ``data:`` URLs.

    Relative URLs, fragments and every other scheme are safe. Entities,
    Markdown backslash escapes and embedded whitespace are decoded first,
    the way a browser would read ``jav&#x61;script:`` or ``java\\tscript:``.
    """
    return not _unsafe_normalised(_normalise(url, markdown=True))


def _unsafe_attribute(value: str) -> bool:
    """An attribute value that could run script: a script URL anywhere in it
    (SVG ``values="…;javascript:…"``, CSS ``url(javascript:…)``) or a
    non-image ``data:`` URL."""
    normalised = _normalise(value)
    return any(scheme in normalised for scheme in _SCRIPT_SCHEMES) or _unsafe_normalised(normalised)


# The scheme check after `](` and `]:` reads a short, decoded prefix only:
# a scheme is at the start, and reading the whole tail at every bracket
# would be quadratic on a line of brackets.
_TARGET_ENTITY = re.compile(r"&(?:#[0-9]{1,8};?|#[xX][0-9a-fA-F]{1,8};?|[A-Za-z][A-Za-z0-9]{1,31};?)")
_LONGEST_SCHEME = 16
_PREFIXES = frozenset(s[:i] for s in (*_SCRIPT_SCHEMES, "data:") for i in range(1, len(s) + 1))


def _target_is_unsafe(text: str, start: int) -> bool:
    """Does the link target beginning at ``text[start]`` use an unsafe scheme?"""
    prefix: list[str] = []
    pos, limit, n = start, start + 256, len(text)
    angle_skipped = False
    while pos < n and pos < limit and len(prefix) < _LONGEST_SCHEME:
        char = text[pos]
        if char <= " " or char == "\x7f":
            pos += 1
            continue
        if char == "<" and not prefix and not angle_skipped:
            angle_skipped = True
            pos += 1
            continue
        if char == "\\" and pos + 1 < n and _MD_ESCAPE.match(text, pos):
            decoded, pos = text[pos + 1], pos + 2
        elif char == "&" and (entity := _TARGET_ENTITY.match(text, pos)):
            decoded, pos = html.unescape(entity.group()), entity.end()
        else:
            decoded, pos = char, pos + 1
        for piece in decoded.lower():
            if piece <= " " or piece == "\x7f":
                continue
            prefix.append(piece)
            joined = "".join(prefix)
            if joined.startswith("data:"):
                return not text[start:].lower().lstrip(" \t\r\n<").startswith(_SAFE_DATA)
            if joined.startswith(_SCRIPT_SCHEMES):
                return True
            if joined not in _PREFIXES:
                return False
    return False


_LINK_TARGET = re.compile(r"\]\(|\]:")


def _neutralise_link_targets(text: str) -> str:
    """Point ``[x](javascript:…)``, ``![x](…)`` and ``[x]: …`` targets at ``#``.

    A ``#`` right after the ``(`` or ``:`` turns whatever follows into a
    fragment (or into a target that no longer parses), so nothing has to
    know where the target ends.
    """
    if "]" not in text:
        return text
    out: list[str] = []
    last = 0
    for match in _LINK_TARGET.finditer(text):
        if _target_is_unsafe(text, match.end()):
            out.append(text[last : match.end()])
            out.append("#")
            last = match.end()
    if not out:
        return text
    out.append(text[last:])
    return "".join(out)


# ── document text (the renderer) ─────────────────────────────────────

_TEXT_SPECIAL = re.compile(r"[<`\\\]]")
_BACKTICKS = re.compile(r"`+")
_TAG_OPENER = re.compile(r"[A-Za-z/!?]")


class _CodeSpans:
    """Backtick runs of one text, for finding a code span's closer in O(log n)."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.by_length: dict[int, list[int]] = {}
        for match in _BACKTICKS.finditer(text):
            self.by_length.setdefault(match.end() - match.start(), []).append(match.start())

    def closer(self, start: int, length: int) -> int | None:
        """End of the code span opened by ``length`` backticks at ``start``.

        Protected only when it cannot be anything else: it closes on the
        same line and holds no ``|`` (a GFM table splits cells first). The
        caller also refuses any opener inside a link target, whose
        destination or title can swallow a backtick. ``None`` otherwise.
        """
        runs = self.by_length.get(length, [])
        index = bisect.bisect_right(runs, start)
        while index < len(runs) and runs[index] < start + length:
            index += 1
        if index >= len(runs):
            return None
        close = runs[index]
        line_end = self.text.find("\n", start)
        if line_end != -1 and close > line_end:
            return None
        if "|" in self.text[start:close]:
            return None
        return close + length


def _skip_space(text: str, pos: int) -> int:
    while pos < len(text) and text[pos] in " \t\r\n":
        pos += 1
    return pos


def _target_end(text: str, pos: int) -> int:
    """Where the inline link target opening at ``text[pos]`` (just after
    ``](``) ends, or ``len(text)`` when it cannot tell.

    Never earlier than where CommonMark would end it, so a backtick before
    this point is never mistaken for the start of inline code.
    """
    n = len(text)
    pos = _skip_space(text, pos)
    if pos < n and text[pos] == "<":
        pos += 1
        while pos < n and text[pos] not in "<>\n":
            pos += 2 if text[pos] == "\\" else 1
        if pos >= n or text[pos] != ">":
            return n
        pos += 1
    else:
        depth = 0
        while pos < n:
            char = text[pos]
            if char == "\\":
                pos += 2
                continue
            if char <= " ":
                break
            if char == "(":
                depth += 1
            elif char == ")":
                if depth == 0:
                    break
                depth -= 1
            pos += 1
    pos = _skip_space(text, pos)
    if pos < n and text[pos] in "\"'(":
        close = ")" if text[pos] == "(" else text[pos]
        pos += 1
        while pos < n and text[pos] != close:
            pos += 2 if text[pos] == "\\" else 1
        if pos >= n:
            return n
        pos = _skip_space(text, pos + 1)
    if pos < n and text[pos] == ")":
        return pos + 1
    return n


def _bracket(text: str, i: int) -> str:
    """The text to emit for the ``]`` at ``i``: ``](#`` / ``]:#`` before a script URL."""
    if text.startswith(("](", "]:"), i) and _target_is_unsafe(text, i + 2):
        return text[i : i + 2] + "#"
    return "]"


def _link_block(text: str, i: int, blocked: int) -> int:
    """At a ``]``: extend ``blocked`` (code spans refused before it) over a link target."""
    if text.startswith("](", i) and i >= blocked:
        return _target_end(text, i + 2)
    if text.startswith("]:", i):
        return len(text)
    return blocked


def _backtick_run(text: str, pos: int) -> int:
    end = pos
    while end < len(text) and text[end] == "`":
        end += 1
    return end - pos


def escape_text(text: str) -> str:
    """Make document text inert as Markdown: ``<`` can no longer open HTML.

    ``<`` followed by a letter, ``/``, ``!`` or ``?`` becomes ``\\<`` (shown
    as ``<`` by every CommonMark renderer), except inside inline code, which
    renders literally anyway. A ``<`` already escaped by an odd run of
    backslashes is left alone. Script-URL link targets are pointed at ``#``.
    """
    text = str(text)
    if "<" not in text and "]" not in text:
        return text
    spans = _CodeSpans(text)
    out: list[str] = []
    pos = 0
    blocked = 0
    while True:
        match = _TEXT_SPECIAL.search(text, pos)
        if match is None:
            out.append(text[pos:])
            break
        i = match.start()
        out.append(text[pos:i])
        char = text[i]
        if char == "\\":
            # An escape consumes the next punctuation character, `<` included.
            if i + 1 < len(text) and _MD_ESCAPE.match(text, i):
                out.append(text[i : i + 2])
                pos = i + 2
            else:
                out.append("\\")
                pos = i + 1
        elif char == "]":
            blocked = _link_block(text, i, blocked)
            piece = _bracket(text, i)
            out.append(piece)
            pos = i + len(piece) - (piece[-1] == "#")
        elif char == "`":
            length = _backtick_run(text, i)
            end = None if i < blocked else spans.closer(i, length)
            if end is None:
                out.append(text[i : i + length])
                pos = i + length
            else:
                out.append(text[i:end])
                pos = end
        else:  # "<"
            if i + 1 < len(text) and _TAG_OPENER.match(text, i + 1):
                out.append("\\<")
            else:
                out.append("<")
            pos = i + 1
    return "".join(out)


# ── Markdown passthrough ─────────────────────────────────────────────

#: Removed with everything inside them.
DANGEROUS_ELEMENTS = frozenset(
    {"script", "style", "iframe", "object", "embed", "frame", "frameset", "applet"}
)
_VOID_DANGEROUS = frozenset({"embed", "frame"})

_FENCE_OPEN = re.compile(r"^( {0,3})(`{3,}+|~{3,}+)(.*)$")
_CONTAINER = re.compile(r"(?:[ \t]*+(?:>|[-+*](?=[ \t]|$)|[0-9]{1,9}[.)](?=[ \t]|$)))*+[ \t]*+")
_HTML_START = re.compile(r"\\?<[A-Za-z/!?]")
_TYPE1 = re.compile(r"<(?:script|pre|style|textarea)(?:[ \t>]|$)", re.IGNORECASE)
_TYPE1_END = re.compile(r"</(?:script|pre|style|textarea)>", re.IGNORECASE)

# CommonMark raw inline HTML (spec 0.31, section 6.6), possessive.
_CM_WS = r"[ \t\r\n]"
_CM_ATTR = (
    rf"{_CM_WS}++[A-Za-z_:][A-Za-z0-9_.:-]*+"
    rf"(?:{_CM_WS}*+={_CM_WS}*+(?:[^ \t\r\n\"'=<>`]++|'[^']*+'|\"[^\"]*+\"))?+"
)
_CM_OPEN = re.compile(rf"<([A-Za-z][A-Za-z0-9-]*+)((?:{_CM_ATTR})*+)({_CM_WS}*+/?>)")
_CM_CLOSE = re.compile(rf"</([A-Za-z][A-Za-z0-9-]*+){_CM_WS}*+>")
_CM_ATTR_ONE = re.compile(
    rf"{_CM_WS}++([A-Za-z_:][A-Za-z0-9_.:-]*+)"
    rf"(?:{_CM_WS}*+={_CM_WS}*+([^ \t\r\n\"'=<>`]++|'[^']*+'|\"[^\"]*+\"))?+"
)
_AUTOLINK = re.compile(r"<([A-Za-z][A-Za-z0-9+.-]{1,31}+):[^\x00-\x20<>]*+>")
# Each domain label is an atomic group: backtracking stays inside one label
# (at most 63 characters), so a failing match is linear.
_LABEL = r"(?>[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)"
_EMAIL_AUTOLINK = re.compile(rf"<[A-Za-z0-9.!#$%&'*+/=?^_`{{|}}~-]++@{_LABEL}(?:\.{_LABEL})*+>")

# What a browser reads as a tag (HTML Living Standard, tokenization §13.2.5).
# Quotes open a value only after `=`; `/` separates attributes like space.
_B_WS = r"[ \t\n\f\r]"
_B_VALUE = r"(?:\"[^\"]*+\"|'[^']*+'|[^ \t\n\f\r>\"'][^ \t\n\f\r>]*+)?+"
_B_ATTR = rf"[^ \t\n\f\r/>][^ \t\n\f\r/>=]*+(?:{_B_WS}*+={_B_WS}*+{_B_VALUE})?+"
_BROWSER_TAG = re.compile(rf"<(/?)([A-Za-z][^ \t\n\f\r/>]*+)((?:[ \t\n\f\r/]++|{_B_ATTR})*+)>")
_BROWSER_ATTR = re.compile(rf"([^ \t\n\f\r/>][^ \t\n\f\r/>=]*+)(?:{_B_WS}*+={_B_WS}*+({_B_VALUE}))?+")
_SANE_NAME = re.compile(r"[A-Za-z_:][A-Za-z0-9_.:-]*+")


def _closer_pattern(name: str, browser: bool) -> re.Pattern[str]:
    if browser:
        return re.compile(rf"</{name}(?=[ \t\n\f\r/>])", re.IGNORECASE)
    return re.compile(rf"</{name}{_CM_WS}*+>", re.IGNORECASE)


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


_Attr = tuple[int, int, str, "str | None"]


def _tag_start(text: str, i: int) -> bool:
    """``<`` at ``i`` followed by an ASCII letter, or by ``/`` and one."""
    nxt = text[i + 1 : i + 2]
    if nxt == "/":
        nxt = text[i + 2 : i + 3]
    return nxt.isascii() and nxt.isalpha()


class _Region:
    """Sanitises one region (a paragraph or an HTML block) of passthrough Markdown."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.out: list[str] = []
        # Closers known to be absent from a position on, per (element, mode):
        # without this, a run of unclosed `<script>` would rescan the tail.
        self.no_closer: dict[tuple[str, bool], int] = {}

    def _find_closer(self, name: str, start: int, browser: bool) -> tuple[int, int] | None:
        key = (name, browser)
        if key in self.no_closer and start >= self.no_closer[key]:
            return None
        match = _closer_pattern(name, browser).search(self.text, start)
        if match is None:
            self.no_closer[key] = start
            return None
        if browser:
            gt = self.text.find(">", match.end())
            return match.start(), (len(self.text) if gt == -1 else gt + 1)
        return match.start(), match.end()

    def _dangerous(self, name: str, closing: bool, tag_end: int, browser: bool) -> int:
        """Drop a dangerous element; returns where scanning resumes."""
        if closing or name in _VOID_DANGEROUS:
            return tag_end
        closer = self._find_closer(name, tag_end, browser)
        # Without a closer, only the opening tag goes: what follows stays as
        # text (or is sanitised as HTML), and no element is left to run.
        return tag_end if closer is None else closer[1]

    def _keep_tag(self, start: int, attrs_start: int, attrs_end: int, attrs: list[_Attr], tail: str) -> None:
        """Re-emit a tag minus dangerous attributes, with inner ``<`` as ``&lt;``.

        Text between attributes (whitespace, a browser's ``/``) is kept.
        """
        pieces = [self.text[start:attrs_start]]
        last = attrs_start
        for attr_start, attr_end, attr_name, value in attrs:
            pieces.append(self.text[last:attr_start])
            last = attr_end
            if attr_name.lower().startswith("on"):
                continue
            if value is not None and _unsafe_attribute(_unquote(value)):
                continue
            pieces.append(self.text[attr_start:attr_end])
        pieces.append(self.text[last:attrs_end])
        pieces.append(tail)
        tag = "".join(pieces)
        # A renderer that does not take this as a tag reads its inside as
        # Markdown, so a link target in an attribute value is checked too.
        self.out.append(_neutralise_link_targets(tag[0] + tag[1:].replace("<", "&lt;")))

    # -- browser rules (HTML blocks) ----------------------------------------

    def html(self, pos: int = 0) -> str:
        text, n = self.text, len(self.text)
        hostile = False
        while pos < n:
            i = text.find("<", pos)
            if i == -1:
                self.out.append(text[pos:])
                break
            self.out.append(text[pos:i])
            if hostile:
                self.out.append("&lt;")
                pos = i + 1
                continue
            autolink = _AUTOLINK.match(text, i)
            if autolink and _unsafe_normalised(autolink.group(1).lower() + ":"):
                self.out.append("&lt;")
                pos = i + 1
                continue
            starts = _tag_start(text, i)
            tag = _BROWSER_TAG.match(text, i) if starts else None
            if tag is None:
                if starts:
                    # An unterminated tag: a browser would read the rest of
                    # this block as its attributes. Everything after is
                    # made text, which also keeps this scan linear.
                    hostile = True
                    self.out.append("&lt;")
                else:
                    self.out.append("<")
                pos = i + 1
                continue
            closing, name = tag.group(1) == "/", tag.group(2).lower()
            if name in DANGEROUS_ELEMENTS:
                pos = self._dangerous(name, closing, tag.end(), browser=True)
                continue
            attrs: list[_Attr] = []
            sane = True
            for attr in _BROWSER_ATTR.finditer(text, tag.start(3), tag.end(3)):
                attr_name, value = attr.group(1), attr.group(2)
                if not _SANE_NAME.fullmatch(attr_name) or (value is not None and _bad_value(value)):
                    sane = False
                    break
                attrs.append((attr.start(), attr.end(), attr_name, value))
            if not sane:
                # Odd names or a quote left open: a renderer and a browser
                # could split this differently, so none of it stays a tag.
                self.out.append("&lt;")
                pos = i + 1
                continue
            self._keep_tag(i, tag.start(3), tag.end(3), attrs, ">")
            pos = tag.end()
        return "".join(self.out)

    # -- CommonMark rules (paragraphs) ---------------------------------------

    def prose(self) -> str:
        text, n = self.text, len(self.text)
        spans = _CodeSpans(text)
        pos = 0
        blocked = 0
        while True:
            match = _TEXT_SPECIAL.search(text, pos)
            if match is None:
                self.out.append(text[pos:])
                break
            i = match.start()
            self.out.append(text[pos:i])
            char = text[i]
            if char == "\\":
                if i + 1 < n and _MD_ESCAPE.match(text, i):
                    self.out.append(text[i : i + 2])
                    pos = i + 2
                else:
                    self.out.append("\\")
                    pos = i + 1
                continue
            if char == "]":
                blocked = _link_block(text, i, blocked)
                piece = _bracket(text, i)
                self.out.append(piece)
                pos = i + len(piece) - (piece[-1] == "#")
                continue
            if char == "`":
                length = _backtick_run(text, i)
                end = None if i < blocked else spans.closer(i, length)
                if end is None:
                    self.out.append(text[i : i + length])
                    pos = i + length
                else:
                    self.out.append(text[i:end])
                    pos = end
                continue
            # "<"
            if text.startswith(("<!", "<?"), i):
                # A comment, declaration or processing instruction is raw
                # HTML that a browser re-reads by its own rules (`--!>` ends
                # a comment): the rest of the paragraph follows browser rules.
                return "".join(self.out) + _neutralise_link_targets(_Region(text[i:]).html())
            autolink = _AUTOLINK.match(text, i)
            if autolink:
                if _unsafe_normalised(autolink.group(1).lower() + ":"):
                    self.out.append("&lt;")
                    pos = i + 1
                else:
                    self.out.append(autolink.group())
                    pos = autolink.end()
                continue
            email = _EMAIL_AUTOLINK.match(text, i)
            if email:
                self.out.append(email.group())
                pos = email.end()
                continue
            closing = _CM_CLOSE.match(text, i)
            if closing:
                name = closing.group(1).lower()
                if name not in DANGEROUS_ELEMENTS:
                    self.out.append(closing.group())
                pos = closing.end()
                continue
            opening = _CM_OPEN.match(text, i)
            if opening:
                name = opening.group(1).lower()
                if name in DANGEROUS_ELEMENTS:
                    pos = self._dangerous(name, False, opening.end(), browser=False)
                    continue
                attrs = [
                    (a.start(), a.end(), a.group(1), a.group(2))
                    for a in _CM_ATTR_ONE.finditer(text, opening.start(2), opening.end(2))
                ]
                self._keep_tag(i, opening.start(2), opening.end(2), attrs, opening.group(3))
                pos = opening.end()
                continue
            # Not a tag, so it must not become one: an incomplete tag here
            # could complete on a line that a renderer reads differently.
            self.out.append("&lt;" if _tag_start(text, i) else "<")
            pos = i + 1
        return "".join(self.out)


def _bad_value(value: str) -> bool:
    """A quoted value left open, or an unquoted one holding quote characters."""
    if value[:1] in ("'", '"'):
        return len(value) < 2 or value[-1] != value[0]
    return any(char in value for char in "\"'`<=")


def _html_start(line: str) -> re.Match[str] | None:
    """Could this line open an HTML block (inside any container)?"""
    return _HTML_START.match(line, _CONTAINER.match(line).end())


def _html_block_end(lines: list[str], start: int) -> int:
    """Index after the last line of the HTML block that opens at ``lines[start]``.

    Never ends earlier than CommonMark would: types 1-5 run to the line
    holding their terminator, types 6-7 to the next blank line.
    """
    line = lines[start]
    rest = line[_CONTAINER.match(line).end() :].lstrip("\\")
    terminator: re.Pattern[str] | str | None = None
    if _TYPE1.match(rest):
        terminator = _TYPE1_END
    elif rest.startswith("<!--"):
        terminator = "-->"
    elif rest.startswith("<?"):
        terminator = "?>"
    elif rest.startswith("<![CDATA["):
        terminator = "]]>"
    elif rest.startswith("<!"):
        terminator = ">"
    if terminator is None:
        end = start
        while end < len(lines) and lines[end].strip():
            end += 1
        return end
    for end in range(start, len(lines)):
        found = (
            terminator.search(lines[end]) if isinstance(terminator, re.Pattern) else terminator in lines[end]
        )
        if found and (
            end > start or not isinstance(terminator, str) or _after_opener(lines[end], terminator)
        ):
            return end + 1
    return len(lines)


def _after_opener(line: str, terminator: str) -> bool:
    """The terminator on the opening line itself, after the opener (`<!-->` counts)."""
    body = line[_CONTAINER.match(line).end() :].lstrip("\\")
    skip = 2 if body.startswith(("<!", "<?")) else 0
    return terminator in body[skip:]


def _fence(line: str) -> tuple[int, str, int] | None:
    """(indent, fence character, length) when the line opens a fenced code block."""
    match = _FENCE_OPEN.match(line)
    if not match:
        return None
    marker, info = match.group(2), match.group(3)
    if marker[0] == "`" and "`" in info:
        return None
    return len(match.group(1)), marker[0], len(marker)


def _closes(line: str, char: str, length: int) -> bool:
    stripped = line.strip()
    return len(stripped) >= length and stripped == char * len(stripped)


def _sanitize_once(text: str) -> str:
    lines = text.split("\n")
    out: list[str] = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            out.append(line)
            i += 1
            continue
        fence = _fence(line)
        if fence:
            indent, char, length = fence
            end = i + 1
            while end < n:
                current = lines[end]
                if _closes(current, char, length):
                    end += 1
                    break
                # Less indented than the opener: a list or quote around the
                # fence may have ended, and the fence with it.
                if current.strip() and len(current) - len(current.lstrip(" ")) < indent:
                    break
                end += 1
            out.extend(lines[i:end])
            i = end
            continue
        if _html_start(line):
            end = _html_block_end(lines, i)
            out.append(_neutralise_link_targets(_Region("\n".join(lines[i:end])).html()))
            i = end
            continue
        end = i + 1
        while end < n and lines[end].strip() and not _fence(lines[end]) and not _html_start(lines[end]):
            end += 1
        out.append(_Region("\n".join(lines[i:end])).prose())
        i = end
    return "\n".join(out)


def sanitize_markdown(text: str) -> str:
    """Remove active HTML from Markdown that is passed through, keep the rest.

    Idempotent. Runs to a fixed point, because removing one construct can
    join the text around it into another (``<scr<script>ipt>``).
    """
    if "<" not in text and "](" not in text and "]:" not in text:
        return text
    for _ in range(4):
        cleaned = _sanitize_once(text)
        if cleaned == text:
            return cleaned
        text = cleaned
    # Still changing: give up on keeping any HTML at all.
    return _sanitize_once(text).replace("<", "&lt;")
