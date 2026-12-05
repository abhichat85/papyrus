"""The README is checked, not just written: its commands run in CI."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from papyrus.formats import support_matrix

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")

SECTIONS = [
    "What Papyrus is",
    "Why Papyrus",
    "Quick demo",
    "Supported formats",
    "Installation",
    "CLI quickstart",
    "Python quickstart",
    "REST API",
    "MCP setup",
    "Docker and self-hosting",
    "Output structure",
    "Architecture",
    "Benchmarks",
    "Privacy and security",
    "Roadmap",
    "Contributing",
    "License",
]


def _renderer():
    spec = importlib.util.spec_from_file_location(
        "render_formats_table", ROOT / "scripts/render_formats_table.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fenced(text: str, lang: str) -> list[str]:
    """The bodies of every ```lang fence."""
    return re.findall(rf"^```{lang}\n(.*?)^```", text, flags=re.S | re.M)


def h2s(text: str) -> list[str]:
    """H2 headings, ignoring anything inside a fence."""
    outside = re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)
    return re.findall(r"^## (.+)$", outside, flags=re.M)


def bash_block_commands(text: str) -> list[str]:
    commands = []
    for body in fenced(text, "bash"):
        for line in body.splitlines():
            line = re.sub(r"\s+#.*$", "", line).strip()
            if line and not line.startswith("#"):
                commands.append(line)
    return commands


def test_readme_sections_in_order():
    assert h2s(README) == SECTIONS


def test_formats_table_matches_the_matrix():
    renderer = _renderer()
    assert renderer.between_markers(README) == renderer.render_matrix_table(support_matrix())


def test_formats_table_says_what_the_matrix_says():
    table = _renderer().between_markers(README)
    for entry in support_matrix():
        assert entry["family"] in table
    assert "Local only, with OCR" in table
    assert "Detected, not converted" in table
    assert "Not in 1.0" in table


def test_every_readme_command_runs_in_ci():
    script_lines = [ln.strip() for ln in (ROOT / "scripts/readme_commands.sh").read_text().splitlines()]
    commands = bash_block_commands(README)
    assert commands
    for cmd in commands:
        assert any(ln.startswith(cmd) for ln in script_lines), cmd


def test_the_python_quickstart_runs_in_ci():
    script = (ROOT / "scripts/readme_commands.sh").read_text()
    blocks = fenced(README, "python")
    assert blocks
    for block in blocks:
        assert block in script


def test_ci_runs_the_readme_script():
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "scripts/readme_commands.sh" in ci
    assert "scripts/render_formats_table.py --check" in ci


def test_install_is_honest_while_pypi_is_not_live():
    # `pip install papyrus-engine` is prose until it is published, never a runnable block.
    for lang in ("bash", "sh"):
        for body in fenced(README, lang):
            assert "pip install papyrus-engine" not in body
    assert "git+https://github.com/abhichat85/papyrus" in README


def test_wording():
    assert "no ai" not in README.lower()
    assert "nothing is stored" not in README.lower()
    assert "vercel.json" not in README and "api/index.py" not in README
