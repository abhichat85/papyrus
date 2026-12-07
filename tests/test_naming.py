"""Package file names: never `manifest.json`, never a Windows device name.

The same table lives in web/lib/package.test.ts; keep them in step.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from papyrus.api.main import app
from papyrus.naming import bundle_stem, output_stem


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


CASES = [
    ("report.pdf", "report"),
    ("manifest.pdf", "manifest-document"),
    ("MANIFEST.docx", "MANIFEST-document"),
    ("con.txt", "con_"),
    ("Lpt9.csv", "Lpt9_"),
    (".pdf", "document"),
    ("notes..md", "notes"),
    ("résumé.docx", "résumé"),
    ("README", "README"),
    ("Q3 report.final.pdf", "Q3 report.final"),
    ("com1", "com1_"),
    ("console.txt", "console"),
    ("manifest..pdf", "manifest-document"),
    ("manifest .pdf", "manifest-document"),
    ("con..txt", "con_"),
]


@pytest.mark.parametrize(("filename", "stem"), CASES)
def test_bundle_stem(filename, stem):
    assert bundle_stem(filename) == stem


def test_cli_stems_follow_the_same_rules():
    assert output_stem(Path("con.txt"), [], set()) == "con_"
    assert output_stem(Path("notes.md"), [], set()) == "notes"


def test_output_stems_flatten_the_tree_and_never_collide(tmp_path):
    (tmp_path / "sub").mkdir()
    used: set[str] = set()
    names = [
        output_stem(tmp_path / rel, [tmp_path], used)
        for rel in ("report.pdf", "report.docx", "sub/report.pdf", "sub-report.txt")
    ]
    assert names == ["report", "report-docx", "sub-report", "sub-report-txt"]


def test_bundle_for_a_file_named_manifest_keeps_the_run_manifest(client, fixtures):
    response = client.post(
        "/v1/convert",
        files={"file": ("manifest.docx", (fixtures / "sample.docx").read_bytes())},
        data={"response_format": "bundle"},
    )
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = archive.namelist()
        assert "manifest-document.md" in names
        assert "manifest-document.json" in names
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["format"] == "docx"
        assert "manifest-document.md" in manifest["outputs"]
