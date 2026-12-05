"""ConversionResult.truncated: a page or slide limit stopped a document."""

from __future__ import annotations

import io
import zipfile

from papyrus import Converter
from papyrus.config import ConvertOptions, Limits


def _opts(**limits) -> ConvertOptions:
    return ConvertOptions(limits=Limits(**limits))


def _pdf(fixtures):
    return (fixtures / "hard" / "financial-12p.pdf").read_bytes()


def test_pdf_over_page_limit_is_truncated(fixtures):
    result = Converter().convert_bytes(_pdf(fixtures), "a.pdf", _opts(max_pdf_pages=5))
    assert result.truncated is True
    assert result.stopped_early is False
    assert result.summary()["truncated"] is True
    assert result.document.metadata["truncated"] is True


def test_pdf_within_limits_is_not_truncated(fixtures):
    result = Converter().convert_bytes(_pdf(fixtures), "a.pdf")
    assert result.truncated is False
    assert result.summary()["truncated"] is False
    assert "truncated" not in result.document.metadata


def test_zip_member_truncation_propagates(fixtures):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("report.pdf", _pdf(fixtures))
    result = Converter().convert_bytes(buf.getvalue(), "a.zip", _opts(max_pdf_pages=5))
    assert result.truncated is True


def test_deck_over_slide_limit_is_truncated(fixtures):
    data = (fixtures / "sample.pptx").read_bytes()
    result = Converter().convert_bytes(data, "d.pptx", _opts(max_slides=1))
    assert result.truncated is True
    assert result.stopped_early is False
    assert Converter().convert_bytes(data, "d.pptx").truncated is False
