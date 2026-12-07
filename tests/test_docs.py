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
PAGES = sorted([*DOCS.glob("*.md"), *(DOCS / "guides").glob("*.md"), *(DOCS / "dev").glob("*.md")])
DEV_PAGES = [DOCS / "dev.md", *sorted((DOCS / "dev").glob("*.md"))]

EXPECTED = [
    "quickstart", "cli", "python", "http-api", "mcp", "docker", "formats", "security",
    "cloud", "claims", "dev", "integrations", "output", "guides/rag-langchain", "guides/rag-llamaindex",
    "guides/mcp-claude-code", "guides/ci", "dev/keys", "dev/limits", "dev/api-reference",
    "in-plain-english", "installation", "interfaces", "configuration", "troubleshooting",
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


def test_a_fence_inside_a_numbered_step_is_still_checked():
    step = "1. **Check it**\n\n   ```bash\n   papyrus --version\n   ```\n"
    assert bash_block_commands(step) == ["papyrus --version"]
    step = "1. **Run**\n\n   ```python\n   x = 1\n\n   y = 2\n   ```\n"
    assert fenced(step, "python") == ["x = 1\n\ny = 2\n"]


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
        "scripts/render_api_reference.py --check",
    ):
        assert needle in ci


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_forbidden_strings(page):
    text = page.read_text()
    for bad in FORBIDDEN:
        assert bad not in text, f"{page.name} contains {bad!r}"
    assert "no ai" not in text.lower()
    assert "nothing is stored" not in text.lower()


def test_install_is_the_pypi_line_and_git_is_never_primary():
    for page in PAGES:
        text = page.read_text()
        assert "PyPI is not live" not in text and "once it is published" not in text, page.name
        for body in fenced(text, "bash"):
            assert "pip install papyrus-engine" not in body, page.name
            assert "uvx" not in body and "claude mcp" not in body, page.name
        # A git install is a "from source" note in prose, never inside a code block.
        for lang in ("sh", "bash", "yaml", "json", "text"):
            for body in fenced(text, lang):
                assert "git+https" not in body, page.name


def test_install_lines_read_pip_install_papyrus_engine():
    assert "pip install papyrus-engine\n" in (DOCS / "quickstart.md").read_text()
    assert "pip install papyrus-engine\n" in (DOCS / "python.md").read_text()
    assert "pip install papyrus-engine\n" in (DOCS / "guides" / "ci.md").read_text()
    assert "uvx --from papyrus-engine papyrus-mcp" in (DOCS / "mcp.md").read_text()


def test_mcp_page_says_how_each_host_was_tested():
    text = (DOCS / "mcp.md").read_text()
    for host in ("Claude Code", "Claude Desktop", "Cursor", "VS Code"):
        assert f"## {host}" in text
    assert text.count("Tested on: ") == 4 and "Tested on: pending" not in text
    assert "Tested on: Claude Code 2.1.273" in text


def test_dev_page_has_no_base_url():
    text = (DOCS / "dev.md").read_text()
    assert "private beta" in text and "request access" in text
    for page in DEV_PAGES:
        urls = re.findall(r"https?://[^\s)>`\"]+", page.read_text())
        assert all(u.startswith(("https://github.com", "http://localhost")) for u in urls), (page.name, urls)


def test_dev_examples_read_the_address_and_key_from_the_environment():
    for page in DEV_PAGES[1:]:
        text = page.read_text()
        if page.name == "api-reference.md":
            continue
        assert "$PAPYRUS_DEV_URL" in text and "$PAPYRUS_DEV_KEY" in text, page.name
    # PAPYRUS_API_KEY is the engine's shared-key guard and PAPYRUS_API_URL the
    # site's engine address: a reader exporting them would break `papyrus serve`.
    for page in DEV_PAGES:
        text = page.read_text()
        assert "PAPYRUS_API_KEY" not in text and "PAPYRUS_API_URL" not in text, page.name


SITE_SOURCES = [
    path
    for folder in ("web/app", "web/components", "web/lib", "web/content", "docs")
    for path in sorted((ROOT / folder).rglob("*"))
    if path.suffix in {".ts", ".tsx", ".md", ".json"}
    and "__golden__" not in path.parts
    and "superpowers" not in path.relative_to(ROOT).parts
    # Unit tests are not public copy; they may name hosts to test the refusal of them.
    and ".test." not in path.name
] + [ROOT / "README.md"]


def test_no_site_page_names_the_hosted_api_address():
    """Public copy says "private beta, request access" and shows no Cloud Run address."""
    assert ROOT / "web/content/PROFILE.md" in SITE_SOURCES and DOCS / "dev.md" in SITE_SOURCES
    for path in SITE_SOURCES:
        text = path.read_text()
        assert "run.app" not in text, path
        assert "papyrus-api." not in text, path


def test_dev_limits_page_states_the_free_plan():
    from papyrus.hosted.plans import PLANS

    free = PLANS["free"]
    text = (DOCS / "dev" / "limits.md").read_text()
    assert f"{free.pages_per_month:,} pages" in text
    assert f"{free.max_file_bytes // (1024 * 1024)} MB" in text
    assert f"{free.max_pages_per_document} pages per document" in text
    assert f"{free.requests_per_minute} requests a minute" in text
    assert f"{free.max_keys} active keys" in text
    for needle in ("too_many_pages", "504", "timeout", "402", "quota_exceeded", "busy", "Retry-After: 10"):
        assert needle in text, needle


def test_keys_page_states_the_revocation_window():
    text = (DOCS / "dev" / "keys.md").read_text()
    for needle in ("pap_live_", "Authorization: Bearer", "x-papyrus-key", "60 seconds", "/dashboard"):
        assert needle in text, needle


def _error_table() -> dict[str, int]:
    rows = re.findall(r"^\| `([a-z_]+)` \| (\d{3}) \|", (DOCS / "errors.md").read_text(), re.M)
    return {code: int(status) for code, status in rows}


def test_errors_page_lists_every_code_with_the_status_the_api_sends():
    from papyrus.api.schemas import ERROR_CODES

    table = _error_table()
    assert set(table) == set(ERROR_CODES)
    gate = (ROOT / "src/papyrus/hosted/gate.py").read_text()
    for code in ("unauthorized", "key_revoked", "rate_limited", "quota_exceeded", "busy", "file_too_large"):
        statuses = {int(s) for s in re.findall(rf'(\d{{3}}),\s*"{code}"', gate)}
        assert statuses == {table[code]}, (code, statuses, table[code])
    assert table["quota_exceeded"] == 402 and table["busy"] == 429 and table["timeout"] == 504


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


def _typography_table() -> dict[str, str]:
    """Code point → replacement, from the table in docs/output.md."""
    text = (DOCS / "output.md").read_text()
    section = text.split("## Typography", 1)[1].split("\n## ", 1)[0]
    table: dict[str, str] = {}
    for row in re.findall(r"^\|(.+)\|(.+)\|$", section, flags=re.M):
        points = re.findall(r"U\+([0-9A-F]{4})", row[0])
        becomes = re.findall(r"`([^`]+)`", row[1])
        if points and becomes:
            for point in points:
                table[chr(int(point, 16))] = becomes[0]
    return table


def test_output_page_lists_every_typography_fold():
    from papyrus.utils.text import _SMART

    assert _typography_table() == _SMART


def test_typography_is_folded_in_extracted_text_and_kept_in_markdown_passed_through(convert_bytes):
    from papyrus import ConvertOptions

    options = ConvertOptions(frontmatter=False)
    source = "He said “hi” — it’s 3–4 days…"
    folded = convert_bytes(source.encode(), "note.txt", options).markdown
    assert 'He said "hi" -- it\'s 3-4 days...' in folded
    assert source in convert_bytes(source.encode(), "note.md", options).markdown
