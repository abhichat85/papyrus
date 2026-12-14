"""The Claude Code skill: valid frontmatter, and it only names tools that exist."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

pytest.importorskip("mcp")

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "integrations" / "claude-code"
SKILL = SKILL_DIR / "skills" / "papyrus" / "SKILL.md"
MCP_INSTALL = "claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp"


def _split(text: str) -> tuple[dict[str, str], str]:
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    assert match, "SKILL.md must start with YAML frontmatter"
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    return meta, match.group(2)


def _registered_tools() -> set[str]:
    from papyrus.mcp.server import build_server

    return {t.name for t in asyncio.run(build_server().list_tools())}


def test_frontmatter():
    meta, _ = _split(SKILL.read_text())
    assert meta["name"] == "papyrus"
    assert 0 < len(meta["description"]) <= 1024
    assert "PDF" in meta["description"]


def test_body_installs_the_mcp_server_verbatim():
    _, body = _split(SKILL.read_text())
    assert MCP_INSTALL in body
    assert "git+https" not in body.split(MCP_INSTALL)[0]  # git is never the primary line
    assert "git+https://github.com/abhichat85/papyrus papyrus-mcp" in body  # the from-source note
    assert "papyrus convert FILE -o out/" in body


def test_every_tool_named_exists_and_all_are_covered():
    _, body = _split(SKILL.read_text())
    registered = _registered_tools()
    named = set(re.findall(r"`((?:inspect|convert|list)_[a-z_]+)`", body))
    assert named <= registered, named - registered
    assert named == registered


def test_wording_and_fences():
    for path in (SKILL, SKILL_DIR / "README.md"):
        text = path.read_text()
        low = text.lower()
        assert "no ai" not in low and "no model" not in low
        assert "pip install papyrus " not in low
        assert "```bash" not in text


def test_ocr_guidance_names_the_mcp_argument_and_the_cli_flag():
    _, body = _split(SKILL.read_text())
    assert "--ocr" in body
    assert "ocr=true" in body
    assert "ocr=true" in (SKILL_DIR / "README.md").read_text()
    assert "Tesseract" in body
    assert "--ocr" in (SKILL_DIR / "README.md").read_text()


def _stub_run(monkeypatch):
    from papyrus.mcp import server

    calls = []

    class Stub:
        def run(self, transport):
            calls.append(transport)

    monkeypatch.setattr(server, "build_server", lambda: Stub())
    return server, calls


def test_papyrus_mcp_no_args_starts_the_server(monkeypatch):
    server, calls = _stub_run(monkeypatch)
    server.main([])
    assert calls == ["stdio"]


def test_papyrus_mcp_ignores_unknown_args_with_a_stderr_note(monkeypatch, capsys):
    server, calls = _stub_run(monkeypatch)
    server.main(["--bogus", "x"])
    out = capsys.readouterr()
    assert calls == ["stdio"]
    assert out.out == "" and "--bogus" in out.err


def test_papyrus_mcp_help_exits_without_serving():
    from papyrus.mcp.server import main

    with pytest.raises(SystemExit) as stop:
        main(["--help"])
    assert stop.value.code == 0
