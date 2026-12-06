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
        (-0.001, "0.00", "-0.00"),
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


@pytest.mark.parametrize(
    ("value", "fmt"),
    [
        (1e28, "#,##0.00"),
        (1e30, "#,##0.00"),
        (1e300, "0.00"),
        (float("inf"), "0.00"),
        (float("-inf"), "#,##0;(#,##0)"),
        (float("nan"), "0"),
        (10**400, "0.00"),
        (-(10**400), "0.00"),
        (10**400, "General"),
    ],
)
def test_extreme_values_never_raise(value, fmt):
    result = format_number(value, fmt)
    assert result is None or isinstance(result, str)
    if value == 1e28:
        assert result == "10,000,000,000,000,000,000,000,000,000.00"


def test_xlsx_cell_of_1e30_converts(convert_bytes):
    wb = Workbook()
    ws = wb.active
    ws.append(["big"])
    ws.append([1e30])
    ws.cell(2, 1).number_format = "#,##0.00"
    buffer = io.BytesIO()
    wb.save(buffer)
    assert (
        "1,000,000,000,000,000,000,000,000,000,000.00"
        in convert_bytes(buffer.getvalue(), "g.xlsx", ConvertOptions()).markdown
    )


def test_xlsx_cell_of_a_400_digit_integer_converts(convert_bytes):
    import zipfile

    wb = Workbook()
    ws = wb.active
    ws.append(["huge"])
    ws.append([12345])
    source = io.BytesIO()
    wb.save(source)
    # openpyxl cannot write such a number, but a crafted file can contain one.
    patched = io.BytesIO()
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(patched, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                data = data.replace(b"<v>12345</v>", b"<v>" + b"1" + b"0" * 399 + b"</v>")
            zout.writestr(item, data)
    assert "1" + "0" * 399 in convert_bytes(patched.getvalue(), "h.xlsx", ConvertOptions()).markdown


def _xlsx_with_patched_values(values: list[bytes], formats: list[str]) -> bytes:
    """A two-column-wide sheet whose numeric cells are rewritten after saving,
    for values openpyxl will not write (a crafted file can contain them)."""
    import zipfile

    wb = Workbook()
    ws = wb.active
    ws.append(["label", "value"])
    for index, fmt in enumerate(formats):
        ws.append([f"row{index}", 1000 + index])
        ws.cell(ws.max_row, 2).number_format = fmt
    source = io.BytesIO()
    wb.save(source)
    patched = io.BytesIO()
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(patched, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                for index, value in enumerate(values):
                    data = data.replace(f"<v>{1000 + index}</v>".encode(), b"<v>" + value + b"</v>")
            zout.writestr(item, data)
    return patched.getvalue()


def test_xlsx_5000_digit_integer_cell_drops_only_its_sheet(convert_bytes):
    # Python's 4300-digit int limit is a security control; it is never raised.
    # A crafted cell may cost its own sheet (with a warning) but not the others.
    import sys
    import zipfile

    wb = Workbook()
    first = wb.active
    first.append(["label", "value"])
    first.append(["row0", 1000])
    second = wb.create_sheet("Other")
    second.append(["name", "qty"])
    second.append(["kept", 7])
    source = io.BytesIO()
    wb.save(source)
    patched = io.BytesIO()
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(patched, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                data = data.replace(b"<v>1000</v>", b"<v>" + b"1" + b"0" * 4999 + b"</v>")
            zout.writestr(item, data)
    before = sys.get_int_max_str_digits()
    result = convert_bytes(patched.getvalue(), "huge.xlsx", ConvertOptions())
    assert sys.get_int_max_str_digits() == before
    assert "Could not read sheet" in result.markdown
    assert "kept" in result.markdown


@pytest.mark.parametrize("fmt", ["General", "0%", "0.00%", '"$"#,##0'])
def test_cell_with_a_400_digit_integer_never_raises(fmt):
    from types import SimpleNamespace

    from papyrus.parsers.office import _cell

    huge = 10**399
    shown = _cell(SimpleNamespace(value=huge, number_format=fmt))
    assert shown
    if "%" in fmt:  # too large for a float: scientific notation, not an error
        assert shown.endswith("%") and "e+401" in shown
    assert _cell(SimpleNamespace(value=huge, number_format=fmt), stored=True)


def test_cell_with_an_integer_past_the_digit_limit_renders_scientific():
    from types import SimpleNamespace

    from papyrus.parsers.office import _cell

    huge = 10**5000
    assert _cell(SimpleNamespace(value=huge, number_format="General")) == "1.000000e+5000"
    assert _cell(SimpleNamespace(value=huge, number_format="General"), stored=True) == "1.000000e+5000"
    assert _cell(SimpleNamespace(value=huge, number_format="0%")) == "1.000000e+5002%"


def test_xlsx_negative_fraction_rounding_to_zero_shows_minus_zero():
    # Excel displays -0.4 under "0" as "-0", and -0.001 under "0.00" as "-0.00".
    assert format_number(-0.4, "0") == "-0"
    assert format_number(-0.001, "0.00") == "-0.00"
    assert format_number(0.4, "0") == "0"
    assert format_number(-0.5, "0") == "-1"
    assert format_number(-0.4, "#,##0;(#,##0)") == "(0)"


def test_xlsx_nan_cell_renders_empty():
    from types import SimpleNamespace

    from papyrus.parsers.office import _cell

    for fmt in ("General", "0.00", "0%", '"$"#,##0'):
        assert _cell(SimpleNamespace(value=float("nan"), number_format=fmt)) == ""
        assert _cell(SimpleNamespace(value=float("nan"), number_format=fmt), stored=True) == ""
