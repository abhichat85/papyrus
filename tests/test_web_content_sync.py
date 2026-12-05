"""The site renders synced copies of the repo's Markdown; they must not drift."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

_spec = importlib.util.spec_from_file_location("sync_web_content", ROOT / "scripts" / "sync_web_content.py")
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
SYNCED = _module.SYNCED


@pytest.mark.parametrize("src,copy", SYNCED)
def test_web_copy_matches_its_source(src, copy):
    assert (ROOT / copy).read_bytes() == (ROOT / src).read_bytes(), "run scripts/sync_web_content.py"
