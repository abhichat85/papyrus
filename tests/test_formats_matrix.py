"""The format support matrix (src/papyrus/formats.json) is the 1.0 contract.

The site's /formats page and the README table are built from it, so these
tests keep the claim and the engine from drifting apart: every registered
parser is listed, and every family we call supported has a fixture that
still converts.
"""

from __future__ import annotations

import pytest

from papyrus import Converter
from papyrus.detect import CODE_LANGS, FORMATS, detect
from papyrus.errors import UnsupportedFormatError
from papyrus.formats import STATUSES, support_matrix

KEYS = {"family", "formats", "status", "extensions", "media_types", "limits", "notes", "fixtures"}


def test_every_registered_format_is_in_the_matrix():
    listed = {f for e in support_matrix() for f in e["formats"]}
    registered = set(Converter().supported_formats()) - {"unknown", "binary"}
    assert registered <= listed


def test_every_supported_family_has_a_fixture_that_converts(fixtures):
    for e in support_matrix():
        if e["status"] in ("supported", "local_only"):
            assert e["fixtures"], e["family"]
            for name in e["fixtures"]:
                Converter().convert(fixtures / name)  # must not raise


def test_entries_have_the_documented_shape():
    families = [e["family"] for e in support_matrix()]
    assert len(families) == len(set(families)), "duplicate family"
    for e in support_matrix():
        assert set(e) == KEYS, e["family"]
        assert e["status"] in STATUSES, e["family"]
        assert all(isinstance(e[k], list) for k in ("formats", "extensions", "media_types", "fixtures"))
        assert all(isinstance(e[k], str) for k in ("family", "limits", "notes"))


def test_fixtures_are_detected_as_one_of_the_familys_formats(fixtures):
    for e in support_matrix():
        for name in e["fixtures"]:
            path = fixtures / name
            assert path.is_file(), f"{e['family']}: missing fixture {name}"
            assert detect(path.name, path.read_bytes()).format in e["formats"], name


def test_extensions_agree_with_detection():
    for e in support_matrix():
        known = {ext for fmt in e["formats"] for ext in FORMATS.get(fmt, ("", ()))[1]}
        if "code" in e["formats"]:
            known |= set(CODE_LANGS)
        for ext in e["extensions"]:
            assert ext.startswith("."), ext
            # OLE2 is recognised by magic bytes alone.
            if e["formats"] and all(fmt in FORMATS for fmt in e["formats"]):
                assert ext in known, f"{e['family']}: {ext} is not detected as {e['formats']}"


def test_detected_only_fixtures_are_refused_with_a_next_step(fixtures):
    for e in support_matrix():
        if e["status"] == "detected_only":
            assert e["fixtures"], e["family"]
            for name in e["fixtures"]:
                with pytest.raises(UnsupportedFormatError, match=r"Convert it to the OOXML equivalent"):
                    Converter().convert(fixtures / name)


def test_support_matrix_returns_a_fresh_copy():
    first = support_matrix()
    first[0]["family"] = "changed"
    assert support_matrix()[0]["family"] != "changed"


def test_hosted_ocr_notes_match_the_engine_warning():
    """The matrix, README and docs promise the same hint the engine gives."""
    from pathlib import Path

    from papyrus.parsers import ocr_notes

    assert ocr_notes.RUN_LOCALLY.lower().startswith("run locally with ocr")
    notes = [e["notes"] for e in support_matrix() if e["family"] in ("PDF (scanned)", "Images")]
    assert len(notes) == 2 and all("run locally with OCR" in n for n in notes)
    root = Path(__file__).resolve().parent.parent
    for page in ("README.md", "docs/formats.md"):
        assert (root / page).read_text().count('"run locally with OCR" warning') == 2, page


def test_not_supported_families_are_refused_not_dumped():
    """Audio and video are not in 1.0: each extension is refused with the documented error."""
    for e in support_matrix():
        if e["status"] == "not_supported":
            for ext in e["extensions"]:
                with pytest.raises(UnsupportedFormatError, match=r"not supported in Papyrus 1\.0"):
                    Converter().convert_bytes(b"\x00\x01 media payload", f"file{ext}")
