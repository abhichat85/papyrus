"""Static checks on the site deploy script (the deploy itself is never run)."""

from __future__ import annotations

import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "deploy_site.sh"


def _samples() -> list[str]:
    source = (ROOT / "scripts" / "make_samples.py").read_text(encoding="utf-8")
    return re.findall(r'OUT\s*/\s*"([^"]+\.\w+)"', source)


def test_script_exists_and_is_executable():
    assert SCRIPT.is_file()
    assert os.access(SCRIPT, os.X_OK)


def test_script_rebuilds_samples_and_deploys():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "set -euo pipefail" in text
    assert "make_samples.py" in text
    assert "vercel deploy --prod" in text


def test_script_checks_every_sample():
    names = _samples()
    assert len(names) >= 4
    text = SCRIPT.read_text(encoding="utf-8")
    # Names are parsed from make_samples.py at run time, so the script must do
    # that rather than hard-code a list that drifts.
    assert "make_samples.py" in text and "OUT /" in text
    assert "web/public/samples" in text
    assert "/convert" in text and "--compressed" in text


def test_script_never_prints_the_environment():
    text = SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"\bprintenv\b|(^|[;&|\s])env(\s|$)|echo \$PAPYRUS", text, re.M)
