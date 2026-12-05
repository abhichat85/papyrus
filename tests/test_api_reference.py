"""docs/dev/api-reference.md is rendered from the API's own OpenAPI document."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "dev" / "api-reference.md"
SCRIPT = ROOT / "scripts" / "render_api_reference.py"


def _renderer():
    spec = importlib.util.spec_from_file_location("render_api_reference", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _schema():
    from papyrus.api.main import app

    return app.openapi()


def test_check_passes_on_the_committed_page():
    proc = subprocess.run([sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_check_fails_on_drift(tmp_path):
    stale = tmp_path / "api-reference.md"
    stale.write_text(PAGE.read_text() + "\nedited by hand\n")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--check", "--path", str(stale)], capture_output=True, text=True
    )
    assert proc.returncode == 1
    assert "render_api_reference.py" in proc.stdout + proc.stderr


def test_rendering_is_deterministic():
    renderer = _renderer()
    assert renderer.render(_schema()) == renderer.render(_schema())


def test_every_endpoint_and_its_parameters_are_listed():
    page = PAGE.read_text()
    schema = _schema()
    for path, operations in schema["paths"].items():
        for method in operations:
            assert f"`{method.upper()} {path}`" in page, (method, path)
    # The form fields of /v1/convert come from the request body schema.
    for field in ("response_format", "include", "chunk_size", "spreadsheet_values"):
        assert f"`{field}`" in page, field


def test_the_error_shape_and_codes_are_documented():
    from papyrus.api.schemas import ERROR_CODES

    page = PAGE.read_text()
    for field in ("error", "code", "detail", "request_id"):
        assert f"`{field}`" in page, field
    for code in ERROR_CODES:
        assert f"`{code}`" in page, code


def test_no_base_url_and_no_version_in_the_page():
    from papyrus import __version__

    page = PAGE.read_text()
    assert "run.app" not in page and "https://" not in page
    # The version changes at every release; the page must not drift with it.
    assert __version__ not in page
