"""Static checks on the site deploy script (the deploy itself is never run)."""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "deploy_site.sh"


def _written_samples(tmp_path: Path) -> list[str]:
    """What make_samples.py really writes, found by running it into a temp dir."""
    spec = importlib.util.spec_from_file_location("make_samples", ROOT / "scripts" / "make_samples.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.OUT = tmp_path
    module.main()
    return sorted(p.name for p in tmp_path.iterdir())


def test_script_exists_and_is_executable():
    assert SCRIPT.is_file()
    assert os.access(SCRIPT, os.X_OK)


def test_script_rebuilds_samples_and_deploys():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "set -euo pipefail" in text
    assert "make_samples.py" in text
    assert "vercel deploy --prod" in text


def test_script_extracts_exactly_the_samples_make_samples_writes(tmp_path):
    written = _written_samples(tmp_path)
    assert len(written) >= 4
    result = subprocess.run(
        ["bash", str(SCRIPT), "--list-samples"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert sorted(result.stdout.split()) == written


def test_script_checks_pages_with_compression():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "web/public/samples" in text
    assert "/convert" in text and "--compressed" in text


def test_script_never_prints_the_environment():
    text = SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"\bprintenv\b|(^|[;&|\s])env(\s|$)|echo \$PAPYRUS", text, re.M)
