"""The examples are run, not just shipped: each one must work as written."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from papyrus import Converter, ConvertOptions

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
FIVE_TOOLS = {
    "inspect_document",
    "convert_document",
    "convert_to_file",
    "convert_to_chunks",
    "list_supported_formats",
}


def run(args: list[str]) -> str:
    env = dict(os.environ)
    # In CI the package is installed; locally this keeps a src checkout importable.
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(ROOT / "src"), env.get("PYTHONPATH", "")]))
    done = subprocess.run(args, capture_output=True, text=True, env=env, cwd=ROOT, timeout=120)
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_folder_to_package_writes_the_bundle_names(tmp_path, fixtures):
    out = run([sys.executable, str(EXAMPLES / "folder_to_package.py"), str(fixtures), str(tmp_path)])
    assert (tmp_path / "sample.md").exists() and (tmp_path / "sample.chunks.jsonl").exists()
    assert "sample.pdf" in out


def test_rag_index_returns_cited_chunks(tmp_path, fixtures):
    Converter().convert(fixtures / "sample.pdf", ConvertOptions(chunk=True)).write(tmp_path)
    out = run(
        [sys.executable, str(EXAMPLES / "rag_index.py"), str(tmp_path / "sample.chunks.jsonl"), "revenue"]
    )
    assert "heading_path" in out and "page" in out
    assert "Annual Report" in out


def test_mcp_server_lists_the_five_tools():
    pytest.importorskip("mcp")
    out = run([sys.executable, str(EXAMPLES / "mcp_check.py")])
    assert out.count("\n") >= 5
    assert set(out.split()) >= FIVE_TOOLS


def test_the_mcp_doc_names_the_five_tools_and_the_setup_line():
    text = (EXAMPLES / "mcp_claude_code.md").read_text()
    assert "claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp" in text
    for tool in FIVE_TOOLS:
        assert tool in text
