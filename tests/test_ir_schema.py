"""The published IR schema (docs/ir.schema.json) describes what the engine emits.

Every fixture that converts must produce an IR that validates. If this
fails after a parser change, either the parser broke the contract or the
change is additive and the schema (and docs/IR.md) need the new field.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from papyrus import Converter
from papyrus.errors import PapyrusError
from papyrus.ir import (
    SCHEMA_VERSION,
    Asset,
    Document,
    ListItem,
    SourceInfo,
    code,
    heading,
    image,
    key_values,
    list_block,
    page_break,
    paragraph,
    quote,
    raw,
    rule,
    table,
)

ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA = json.loads((ROOT / "docs" / "ir.schema.json").read_text(encoding="utf-8"))


def test_the_schema_is_itself_valid():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)


def test_the_schema_names_the_current_version():
    assert SCHEMA["properties"]["schema_version"]["const"] == SCHEMA_VERSION


@pytest.mark.parametrize(
    "path",
    sorted(p for p in FIXTURES.rglob("*") if p.is_file()),
    ids=lambda p: str(p.relative_to(FIXTURES)),
)
def test_every_fixture_ir_validates(path):
    try:
        result = Converter().convert(path)
    except PapyrusError:
        pytest.skip("not convertible by design")
    jsonschema.validate(result.document.to_dict(), SCHEMA)


def test_every_block_type_validates_and_bad_blocks_do_not():
    """Covers every block type in one hand-built document.

    The fixtures exercise image and assets too (hard/photo.png); this one
    also pins the schema for the block types a fixture hits only rarely.
    """
    doc = Document(source=SourceInfo(filename="x.md", format="markdown", size_bytes=1, sha256="0" * 64))
    doc.extend(
        [
            heading("Title", 1),
            paragraph("Text."),
            list_block([ListItem("a", [ListItem("b", checked=True)])], ordered=True),
            table([["1", "2"]], header=["a", "b"], caption="Totals"),
            code("x = 1", lang="python"),
            quote("Said."),
            image("A chart", "assets/img-001.png", "img-001"),
            rule(),
            page_break(2, label="ii"),
            key_values({"From": "a@example.com"}),
            raw("<br>"),
        ]
    )
    doc.assets.append(Asset("img-001", "img-001.png", "image/png", b"\x89PNG", 10, 20))
    data = doc.to_dict()
    jsonschema.validate(data, SCHEMA)
    assert {b["type"] for b in data["blocks"]} == set(SCHEMA["$defs"]["Block"]["properties"]["type"]["enum"])

    for bad in (
        {"type": "heading", "content": "No level"},
        {"type": "table", "content": "not a table"},
        {"type": "page_break", "content": None},
        {"type": "mystery", "content": "x"},
    ):
        broken = {**data, "blocks": [bad]}
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(broken, SCHEMA)
