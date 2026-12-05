from __future__ import annotations

import io

import pytest
from openpyxl import Workbook

from papyrus.config import ConvertOptions
from papyrus.parsers.numfmt import format_number


@pytest.mark.parametrize(
    ("value", "fmt", "expected"),
    [
        (310000, '"$"#,##0', "$310,000"),
        (-22000, '"$"#,##0', "-$22,000"),
        (1234.5, "#,##0.00", "1,234.50"),
        (1234.5, "0.00", "1234.50"),
        (1234567, "#,##0", "1,234,567"),
        (12.5, "0", "13"),
        (2.5, "#,##0", "3"),
        (-2.5, "#,##0", "-3"),
        (0.5, "0", "1"),
        (1.005, "0.00", "1.01"),
        (2.675, "0.00", "2.68"),
        (-0.001, "0.00", "0.00"),
        (1234.5, "[$\u20ac-x]#,##0.00", "\u20ac1,234.50"),
        (2500, '#,##0 "kr"', "2,500 kr"),
        (1500, "#,##0;(#,##0)", "1,500"),
        (-1500, "#,##0;(#,##0)", "(1,500)"),
        (0, '#,##0;(#,##0);"-"', None),
        (5, "0000", "0005"),
    ],
)
def test_known_formats(value, fmt, expected):
    assert format_number(value, fmt) == expected


@pytest.mark.parametrize(
    "fmt",
    [
        "General",
        "",
        "0.00E+00",
        "# ?/?",
        "[Red]#,##0",
        "[>100]#,##0",
        "#,##0,",
        "@",
        "#,##0.##",
        "yyyy-mm-dd",
    ],
)
def test_unknown_formats_fall_back(fmt):
    assert format_number(1234.5, fmt) is None


def test_xlsx_keeps_separators_and_unknown_formats_unchanged(convert_bytes):
    wb = Workbook()
    ws = wb.active
    ws.append(["Label", "Value"])
    for label, value, fmt in [
        ("usd", 310000, '"$"#,##0'),
        ("fixed", 1234.5, "#,##0.00"),
        ("sci", 1234.5, "0.00E+00"),
        ("plain", 1234.5, "General"),
    ]:
        ws.append([label, value])
        ws.cell(ws.max_row, 2).number_format = fmt
    buffer = io.BytesIO()
    wb.save(buffer)
    markdown = convert_bytes(buffer.getvalue(), "f.xlsx", ConvertOptions()).markdown
    assert "$310,000" in markdown
    assert "1,234.50" in markdown
    assert "1234.5" in markdown  # General and scientific fall back to today's rendering
    stored = convert_bytes(buffer.getvalue(), "f.xlsx", ConvertOptions(spreadsheet_values="stored")).markdown
    assert "310000" in stored and "$310,000" not in stored
