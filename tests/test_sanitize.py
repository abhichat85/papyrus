"""Active content never survives into the Markdown.

Two policies (see `papyrus.utils.sanitize` and docs/output.md):

- document text is text: a `<` that could open HTML is escaped;
- Markdown that is passed through keeps its benign HTML and loses its
  active HTML (script-like elements, `on*=` handlers, script URLs).
"""

from __future__ import annotations

import io
import json
import time

import pytest

from papyrus.converter import convert_bytes
from papyrus.utils.sanitize import escape_text, is_safe_url, sanitize_markdown

XSS = "<script>alert(document.domain)</script>"
IMG = "<img src=x onerror=alert(1)>"


def _active(markdown: str) -> list[str]:
    """Live script a browser would find if the Markdown reached it as HTML.

    Deliberately harsher than a Markdown renderer: everything outside a
    backslash escape is parsed as HTML, so a tag that survives anywhere is
    caught. Script-URL Markdown link targets count too.
    """
    import re

    from bs4 import BeautifulSoup

    found = re.findall(r"\]\(\s*<?\s*javascript:", markdown, flags=re.IGNORECASE)
    soup = BeautifulSoup(markdown.replace("\\<", "&lt;"), "html.parser")
    for tag in soup.find_all(True):
        if tag.name in {"script", "iframe", "object", "embed", "style", "frame", "applet"}:
            found.append(tag.name)
        for name, value in tag.attrs.items():
            value = " ".join(value) if isinstance(value, list) else str(value)
            if name.lower().startswith("on") or "javascript:" in value.lower().replace(" ", ""):
                found.append(f"{tag.name}[{name}]")
    return found


# ── is_safe_url ──────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "JavaScript:alert(1)",
        " javascript:alert(1)",
        "java\tscript:alert(1)",
        "jav&#x61;script:alert(1)",
        "jav&#97;script:alert(1)",
        "javascript&colon;alert(1)",
        "javascript\\:alert(1)",
        "vbscript:msgbox(1)",
        "livescript:x",
        "data:text/html,<script>alert(1)</script>",
        "data:image/svg+xml,<svg onload=alert(1)>",
        "DATA:text/html;base64,PHNjcmlwdD4=",
    ],
)
def test_unsafe_urls(url):
    assert not is_safe_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/a?b=javascript:c",
        "http://x",
        "mailto:a@b.c",
        "/relative/path.png",
        "image.png",
        "#anchor",
        "assets/img-001.png",
        "data:image/png;base64,iVBORw0KGgo=",
        "data:image/jpeg;base64,/9j/",
        "",
    ],
)
def test_safe_urls(url):
    assert is_safe_url(url)


# ── document text ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("<script>alert(1)</script>", "\\<script>alert(1)\\</script>"),
        (IMG, "\\<img src=x onerror=alert(1)>"),
        ("a < b and 3<4", "a < b and 3<4"),
        ("<!-- c --> <?php ?>", "\\<!-- c --> \\<?php ?>"),
        ("already \\<b> escaped", "already \\<b> escaped"),
        ("two \\\\<b> backslashes", "two \\\\\\<b> backslashes"),
        ("code `<b>` stays", "code `<b>` stays"),
        ("[a](javascript:alert(1))", "[a](#javascript:alert(1))"),
        ("`[a](javascript:alert(1))`", "`[a](javascript:alert(1))`"),
        ("[a](https://x) then `<b>`", "[a](https://x) then `<b>`"),
        ('[a](u "`") <b> `', '[a](u "`") \\<b> `'),
        ("| `x | <b> ` |", "| `x | \\<b> ` |"),
    ],
)
def test_escape_text(text, expected):
    assert escape_text(text) == expected


def test_html_entity_text_stays_text():
    """S7: `&lt;script&gt;` in HTML is text and must not become a tag."""
    html = b"<html><body><p>Write &lt;script&gt;alert(1)&lt;/script&gt; to test.</p></body></html>"
    markdown = convert_bytes(html, "page.html").markdown
    assert "\\<script>alert(1)\\</script>" in markdown
    assert not _active(markdown)


def test_messy_html_entities_are_escaped(fixtures):
    path = fixtures / "hard" / "messy.html"
    if not path.exists():
        pytest.skip("hard fixtures not built")
    markdown = convert_bytes(path.read_bytes(), "messy.html").markdown
    assert "\\<entities>" in markdown
    assert "<entities>" not in markdown.replace("\\<entities>", "")


def test_docx_text_that_looks_like_html_is_escaped():
    """S7: a Word paragraph that reads `<img src=x onerror=…>` is text."""
    docx = pytest.importorskip("docx")
    document = docx.Document()
    document.add_paragraph(IMG)
    document.add_heading("<b>Heading</b>", level=2)
    table = document.add_table(rows=2, cols=1)
    table.cell(0, 0).text = "Header"
    table.cell(1, 0).text = XSS
    buffer = io.BytesIO()
    document.save(buffer)
    markdown = convert_bytes(buffer.getvalue(), "evil.docx").markdown
    assert "\\<img src=x onerror=alert(1)>" in markdown
    assert "## \\<b>Heading\\</b>" in markdown
    assert "\\<script>" in markdown
    assert not _active(markdown)


def test_docx_javascript_hyperlink_is_dropped():
    docx = pytest.importorskip("docx")
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.oxml.ns import qn
    from docx.oxml.shared import OxmlElement

    document = docx.Document()
    paragraph = document.add_paragraph("see ")
    rel = paragraph.part.relate_to("javascript:alert(1)", RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rel)
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "click"
    run.append(text)
    link.append(run)
    paragraph._p.append(link)
    buffer = io.BytesIO()
    document.save(buffer)
    markdown = convert_bytes(buffer.getvalue(), "link.docx").markdown
    assert "click" in markdown
    assert "javascript:" not in markdown


# ── HTML parser: images ──────────────────────────────────────────────


def test_html_javascript_image_sources_are_dropped():
    html = (
        b"<html><body><h1>H</h1><p>text <img src='javascript:alert(3)' alt='inline'></p>"
        b"<img src=' JaVaScRiPt:alert(4)' alt='block'>"
        b"<img src='data:text/html,x' alt='data'>"
        b"<a href='jav&#x61;script:alert(2)'>clickme</a>"
        b"<p><img src='ok.png' alt='fine'></p></body></html>"
    )
    markdown = convert_bytes(html, "p.html").markdown
    assert "javascript" not in markdown.lower()
    assert "data:text/html" not in markdown
    assert "clickme" in markdown
    assert "![fine](ok.png)" in markdown


# ── Markdown passthrough ─────────────────────────────────────────────


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (f"a {XSS} b", "a  b"),
        ("<style>body{}</style>x", "x"),
        ("<iframe src='//evil'></iframe>x", "x"),
        ("<object data=x>fallback</object>y", "y"),
        ("<embed src=x>y", "y"),
        ("<SCRIPT>x</SCRIPT>y", "y"),
        (IMG, "<img src=x >"),
        ('<a href="javascript:alert(1)">t</a>', "<a >t</a>"),
        ('<a href="https://ok">t</a>', '<a href="https://ok">t</a>'),
        ("<div onclick='x()' class=c>t</div>", "<div  class=c>t</div>"),
        ("[x](javascript:alert(1))", "[x](#javascript:alert(1))"),
        ("![x](javascript:alert(1))", "![x](#javascript:alert(1))"),
        ("[x]: javascript:alert(1)", "[x]:# javascript:alert(1)"),
        ("<javascript:alert(1)>", "&lt;javascript:alert(1)>"),
        ("<svg onload=alert(1)>", "<svg >"),
        ("<scr<script>ipt>alert(1)</script>", "<scr&lt;script>ipt>alert(1)"),
    ],
)
def test_sanitize_removes_active_html(source, expected):
    assert sanitize_markdown(source) == expected


@pytest.mark.parametrize(
    "source",
    [
        "# Title\n\nBody **text** with a [link](https://example.com).\n\n- one\n- two\n",
        "Line<br>break, H<sub>2</sub>O, x<sup>2</sup>",
        "<details>\n<summary>More</summary>\n\nHidden *text*.\n\n</details>",
        '<table>\n<tr><td align="right">1</td></tr>\n</table>',
        "```html\n<script>alert(1)</script>\n<img src=x onerror=alert(1)>\n```",
        "~~~\n<iframe></iframe>\n~~~",
        "Use the `<script>` tag, or `<img onerror=…>`.",
        "a < b, 3 <= 4, x << 2",
        "<https://example.com> and <me@example.com>",
        "Mail <me@mail.example.com> or see <https://example.com/a?b=c>.",
        "![diagram](data:image/png;base64,iVBORw0KGgo=)",
        "<!-- papyrus:page 2 -->",
        "| a | b |\n|---|---|\n| 1<br>2 | `x` |",
        "Escaped \\<script> stays escaped",
        "Inline code `[x](javascript:alert(1))` is literal.",
    ],
)
def test_sanitize_keeps_ordinary_markdown(source):
    assert sanitize_markdown(source) == source


@pytest.mark.parametrize(
    "attack",
    [
        # A comment that a browser closes early with `--!>`.
        "<!-- --!><img src=x onerror=alert(1)> -->",
        # Backticks inside an HTML block are not code.
        "<div>\n`<img src=x onerror=alert(1)>`\n</div>",
        "> <div>\n> `<img src=x onerror=alert(1)>`",
        # A table splits cells before inline code is found.
        "| a |\n|---|\n| `x | <img src=x onerror=alert(1)> ` |",
        # A link title swallows the opening backtick.
        '[x](y "`") <img src=x onerror=alert(1)> `',
        # A fence inside an HTML block is raw HTML, not code.
        "<pre>\n```\n<img src=x onerror=alert(1)>\n```\n</pre>",
        # A list item can end a fence that started inside it.
        "1. a\n\n   ```\n   x\n2. <img src=x onerror=alert(1)>\n   ```",
        # A tag split across lines that a renderer reads differently.
        'x <a title="\n- <img src=x onerror=alert(1)> ">',
        # Browser-only attribute syntax inside an HTML block.
        "<div>\n<svg/onload=alert(1)>\n<img src=x\nonerror=alert(1)>\n</div>",
        # Entity-encoded and case-mixed schemes.
        '<a href="jav&#x61;script:alert(1)">x</a>',
        "[x](JaVaScRiPt:alert(1))",
        "<svg><a><animate attributeName=href values=javascript:alert(1) /></a></svg>",
        # After a comment the paragraph follows browser rules; links still checked.
        "<!-- x --> [y](javascript:alert(1))",
        "x <!-- y --> `[z](javascript:alert(1))`",
        # A link target inside an attribute a renderer may not take as a tag.
        '<a title="[x](javascript:alert(1))">t</a>',
    ],
)
def test_sanitize_defeats_known_bypasses(attack):
    cleaned = sanitize_markdown(attack)
    assert not _active(cleaned), cleaned
    assert sanitize_markdown(cleaned) == cleaned


def test_markdown_file_passthrough_is_sanitized():
    md = f"# Title\n\nNormal text.\n\n{XSS}\n\n{IMG}\n\n```html\n{XSS}\n```\n"
    markdown = convert_bytes(md.encode(), "note.md").markdown
    assert XSS not in markdown.split("```html")[0]
    assert IMG not in markdown
    assert f"```html\n{XSS}\n```" in markdown
    assert "Normal text." in markdown


def _notebook(*cells) -> bytes:
    return json.dumps(
        {
            "cells": list(cells),
            "metadata": {"kernelspec": {"language": "python"}},
            "nbformat": 4,
            "nbformat_minor": 5,
        }
    ).encode()


def test_notebook_markdown_and_outputs_are_sanitized():
    data = _notebook(
        {"cell_type": "markdown", "source": [f"intro {XSS}"]},
        {
            "cell_type": "code",
            "source": ["print(1)"],
            "execution_count": 1,
            "outputs": [
                {"output_type": "execute_result", "data": {"text/html": [f"<b>out</b>{IMG}"]}},
                {"output_type": "display_data", "data": {"text/markdown": [f"md-out {XSS}"]}},
            ],
        },
    )
    markdown = convert_bytes(data, "evil.ipynb").markdown
    assert not _active(markdown), markdown
    assert "intro" in markdown and "md-out" in markdown and "\n\nout\n" in markdown


def test_notebook_html_dataframe_becomes_a_table():
    frame = (
        "<div><style scoped>.dataframe tbody tr th {vertical-align: top;}</style>"
        '<table border="1" class="dataframe"><thead><tr style="text-align: right;">'
        "<th></th><th>name</th><th>score</th></tr></thead><tbody>"
        "<tr><th>0</th><td>ada</td><td>91</td></tr>"
        "<tr><th>1</th><td>bob</td><td>78</td></tr></tbody></table></div>"
    )
    data = _notebook(
        {
            "cell_type": "code",
            "source": ["df"],
            "execution_count": 1,
            "outputs": [
                {"output_type": "execute_result", "data": {"text/html": [frame], "text/plain": ["x"]}}
            ],
        }
    )
    result = convert_bytes(data, "frame.ipynb")
    tables = [b for b in result.document.blocks if b.type == "table"]
    assert len(tables) == 1
    assert tables[0].content.header == ["", "name", "score"]
    assert "| 0 | ada | 91 |" in result.markdown
    assert "vertical-align" not in result.markdown
    assert not any(b.type == "raw" for b in result.document.blocks)


def test_renderer_backstops_raw_blocks_from_any_source():
    """IR loaded from JSON (or a plugin parser) still renders sanitized."""
    from papyrus.ir import Document, SourceInfo, raw
    from papyrus.renderers.markdown import MarkdownRenderer

    doc = Document(source=SourceInfo(filename="x.md", format="markdown"), blocks=[raw(f"hi {XSS} {IMG}")])
    markdown = MarkdownRenderer().render(doc)
    assert not _active(markdown)


# ── linear time ──────────────────────────────────────────────────────

N = 50_000


@pytest.mark.parametrize(
    "hostile",
    [
        "<a x='>' " * (N // 9),
        '<a b="' * (N // 6),
        "<script>" * (N // 8),
        "](" * (N // 2),
        "](&#" * (N // 4),
        "`" * N,
        "` `` ``` " * (N // 9),
        "<div>\n" + "<a " * (N // 3),
        "<!--" * (N // 4),
        "x <" * (N // 3),
        "[x](" + "(" * N,
        "<a\n" * (N // 3),
    ],
    ids=lambda s: repr(s[:12]),
)
def test_sanitizer_is_linear(hostile):
    started = time.perf_counter()
    sanitize_markdown(hostile)
    escape_text(hostile)
    assert time.perf_counter() - started < 2.0
