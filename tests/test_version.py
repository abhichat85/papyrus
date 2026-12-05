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


def test_source_tree_fallback_version_matches_pyproject():
    # __init__ falls back to a literal when the package is not installed
    # (the source-tree fallback); it must not drift from pyproject.
    import re

    source = (ROOT / "src" / "papyrus" / "__init__.py").read_text()
    match = re.search(r'except PackageNotFoundError:.*\n\s+__version__ = "([^"]+)"', source)
    assert match, "fallback version literal not found"
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    assert match.group(1) == pyproject


def test_release_is_1_0_0_everywhere():
    import json as _json

    assert tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"] == "1.0.0"
    server = _json.loads((ROOT / "server.json").read_text())
    assert server["version"] == "1.0.0"
    assert [p["version"] for p in server["packages"]] == ["1.0.0"]
    changelog = (ROOT / "CHANGELOG.md").read_text()
    assert "## [1.0.0]" in changelog and "## [Unreleased]" not in changelog
    assert (ROOT / "web" / "content" / "CHANGELOG.md").read_text() == changelog
