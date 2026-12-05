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


def test_web_plans_copy_is_generated_from_the_plans():
    """/pricing and /dev read the Free plan's figures from web/content/plans.json."""
    import json
    from dataclasses import asdict

    from papyrus.hosted.plans import PLANS

    copy = ROOT / "web" / "content" / "plans.json"
    assert copy.read_text() == _module.render_plans(), "run scripts/sync_web_content.py"
    assert json.loads(copy.read_text()) == {name: asdict(plan) for name, plan in PLANS.items()}
