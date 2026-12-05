"""The developer docs are checked, not just written: their commands run in CI."""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from doc_helpers import bash_block_commands, fenced

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PAGES = sorted([*DOCS.glob("*.md"), *(DOCS / "guides").glob("*.md")])

EXPECTED = [
    "quickstart", "cli", "python", "http-api", "mcp", "docker", "formats", "security",
    "cloud", "dev", "integrations", "output", "guides/rag-langchain", "guides/rag-llamaindex",
    "guides/mcp-claude-code", "guides/ci",
]  # fmt: skip

FORBIDDEN = ["pip install papyrus ", "--output ", "run.app"]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), *args], capture_output=True, text=True
    )


@pytest.mark.parametrize("name", EXPECTED)
def test_page_exists(name):
    assert (DOCS / f"{name}.md").read_text().strip()


def test_existing_reference_pages_stay_put():
    assert (DOCS / "IR.md").exists() and (DOCS / "errors.md").exists()
    assert "errors.md" in (DOCS / "http-api.md").read_text()
    assert "IR.md" in (DOCS / "python.md").read_text()


def test_cli_docs_are_current():
    proc = _run("render_cli_docs.py", "--check")
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_formats_docs_are_current():
    proc = _run("render_formats_table.py", "--check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    renderer = _load("render_formats_table")
    from papyrus.formats import support_matrix

    page = (DOCS / "formats.md").read_text()
    assert renderer.between_markers(page) == renderer.render_matrix_table(support_matrix())


def test_every_docs_command_runs_in_ci():
    script = [ln.strip() for ln in (ROOT / "scripts/doc_commands.sh").read_text().splitlines()]
    seen = 0
    for page in PAGES:
        for cmd in bash_block_commands(page.read_text()):
            seen += 1
            assert any(ln.startswith(cmd) for ln in script), f"{page.name}: {cmd}"
    assert seen


def test_every_docs_python_block_runs_in_ci():
    scripts = "".join(
        (ROOT / "scripts" / name).read_text() for name in ("doc_commands.sh", "doc_integration_snippets.sh")
    )
    seen = 0
    for page in PAGES:
        for block in fenced(page.read_text(), "python"):
            seen += 1
            assert block in scripts, f"{page.name}: {block.splitlines()[0]}"
    assert seen


def test_the_integration_snippets_script_does_not_skip():
    script = (ROOT / "scripts/doc_integration_snippets.sh").read_text()
    assert "skipping" not in script and "if has" not in script
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "scripts/doc_integration_snippets.sh" in ci


def test_cli_docs_check_is_terminal_independent():
    env = {k: v for k, v in os.environ.items() if k not in ("LINES", "COLUMNS")}
    env.update(GITHUB_ACTIONS="true", FORCE_COLOR="1", TERM="dumb")
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/render_cli_docs.py"), "--check"],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_ci_runs_the_docs_checks():
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    for needle in (
        "scripts/doc_commands.sh",
        "scripts/render_cli_docs.py --check",
        "scripts/render_formats_table.py --check",
    ):
        assert needle in ci


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_forbidden_strings(page):
    text = page.read_text()
    for bad in FORBIDDEN:
        assert bad not in text, f"{page.name} contains {bad!r}"
    assert "no ai" not in text.lower()
    assert "nothing is stored" not in text.lower()


def test_install_is_honest_while_pypi_is_not_live():
    for page in PAGES:
        text = page.read_text()
        for lang in ("bash",):
            for body in fenced(text, lang):
                assert "pip install papyrus-engine" not in body, page.name
                assert "uvx" not in body and "claude mcp" not in body, page.name


def test_mcp_page_covers_each_host_with_a_pending_test_line():
    text = (DOCS / "mcp.md").read_text()
    for host in ("Claude Code", "Claude Desktop", "Cursor", "VS Code"):
        assert f"## {host}" in text
    assert text.count("Tested on: pending") == 4


def test_dev_page_has_no_base_url():
    text = (DOCS / "dev.md").read_text()
    assert "private beta" in text and "request access" in text
    urls = re.findall(r"https?://[^\s)>`\"]+", text)
    assert all(u.startswith(("https://github.com", "http://localhost")) for u in urls), urls


def test_http_api_page_documents_the_contract():
    text = (DOCS / "http-api.md").read_text()
    for needle in (
        "/v1/convert", "/v1/chunk", "/v1/compare", "/v1/detect", "/v1/inspect", "/v1/formats",
        "include=", "X-Request-Id", "X-Papyrus-Pages", "http://localhost:8787", "errors.md",
        "request_id",
    ):  # fmt: skip
        assert needle in text, needle


def test_python_fences_in_guides_are_valid_python():
    for page in PAGES:
        for body in fenced(page.read_text(), "python"):
            compile(body, page.name, "exec")


def test_cli_usage_lines_come_from_each_commands_own_arguments():
    text = (DOCS / "cli.md").read_text()
    assert "papyrus convert [OPTIONS] PATHS...\n" in text
    assert "papyrus inspect [OPTIONS] PATH\n" in text
    assert "papyrus formats [OPTIONS]\n" in text
    assert "papyrus serve [OPTIONS]\n" in text
