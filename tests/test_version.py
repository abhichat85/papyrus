"""One version, everywhere it is published."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import papyrus

ROOT = Path(__file__).parent.parent


def test_version_matches_pyproject_and_server_json():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    server = json.loads((ROOT / "server.json").read_text())
    assert papyrus.__version__ == pyproject
    assert server["version"] == pyproject
    assert all(p["version"] == pyproject for p in server["packages"])
