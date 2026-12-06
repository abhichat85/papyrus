"""What ships on PyPI: the wheel carries the package data and nothing else."""

from __future__ import annotations

import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent

pytestmark = pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not on PATH")


def _build(tmp_path: Path, *args: str) -> None:
    subprocess.run(["uv", "build", *args, "-o", str(tmp_path)], cwd=ROOT, check=True, capture_output=True)


def test_wheel_ships_the_package_data(tmp_path):
    _build(tmp_path, "--wheel")
    with zipfile.ZipFile(next(tmp_path.glob("*.whl"))) as whl:
        names = whl.namelist()
    assert "papyrus/formats.json" in names
    assert not any(n.startswith(("tests/", "web/", "docs/")) for n in names)


def test_sdist_leaks_no_working_files(tmp_path):
    _build(tmp_path, "--sdist")
    with tarfile.open(next(tmp_path.glob("*.tar.gz"))) as tar:
        names = tar.getnames()
    leaked = [
        n
        for n in names
        if any(part in n.split("/") for part in ("node_modules", ".claude", ".superpowers", ".next", ".venv"))
        or n.split("/", 1)[-1].startswith(("web/", "docs/superpowers/"))
    ]
    assert not leaked, leaked[:10]
    # The tests need fixtures the sdist does not carry, so they are not shipped either.
    assert not any(n.split("/", 1)[-1].startswith("tests/") for n in names)
    assert any(n.endswith("/src/papyrus/formats.json") for n in names)
