from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def _stale(output: Path, *sources: Path) -> bool:
    return not output.exists() or any(output.stat().st_mtime < s.stat().st_mtime for s in sources)


def pytest_sessionstart(session) -> None:
    """Build the binary fixtures if they are missing or stale.

    This runs before collection, so tests parametrized over the fixture
    directory (the IR schema test) see the hard set too.
    """
    here = Path(__file__).parent
    generator = here / "make_fixtures.py"
    if _stale(FIXTURES / "sample.docx", generator):
        subprocess.run([sys.executable, str(generator)], check=True, capture_output=True)
    hard = here / "make_hard_fixtures.py"
    # financial-12p.pdf is written last, by bench/make_long_pdf.py.
    if _stale(FIXTURES / "hard" / "financial-12p.pdf", hard, here.parent / "bench" / "make_long_pdf.py"):
        subprocess.run([sys.executable, str(hard)], check=True, capture_output=True)


@pytest.fixture
def fixtures() -> Path:
    return FIXTURES


@pytest.fixture
def convert():
    from papyrus import Converter

    return Converter().convert


@pytest.fixture
def convert_bytes():
    from papyrus import Converter

    return Converter().convert_bytes
