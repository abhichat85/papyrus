"""The examples are run, not just shipped: each one must work as written."""

from __future__ import annotations

import os
import shutil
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


def test_folder_to_package_names_outputs_like_the_cli(tmp_path, fixtures):
    src, out_dir = tmp_path / "in", tmp_path / "out"
    src.mkdir()
    for name in ("sample.pdf", "sample.docx"):
        shutil.copy(fixtures / name, src / name)
    (src / "sub").mkdir()
    shutil.copy(fixtures / "sample.md", src / "sub" / "skipped.md")
    out = run([sys.executable, str(EXAMPLES / "folder_to_package.py"), str(src), str(out_dir)])
    # Sorted order: sample.docx takes the bare stem, sample.pdf gets its extension.
    assert (out_dir / "sample.md").exists() and (out_dir / "sample.chunks.jsonl").exists()
    assert (out_dir / "sample-pdf.md").exists() and (out_dir / "sample-pdf.chunks.jsonl").exists()
    assert not (out_dir / "skipped.md").exists() and not (out_dir / "sub-skipped.md").exists()
    assert "sample.pdf" in out and "sample-pdf.md" in out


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


def test_a_failed_file_does_not_reserve_its_stem_and_matches_the_cli(tmp_path, fixtures):
    src = tmp_path / "in"
    src.mkdir()
    (src / "sample.docx").write_bytes(b"this is not a docx file at all")
    shutil.copy(fixtures / "sample.pdf", src / "sample.pdf")

    ours = tmp_path / "ours"
    run([sys.executable, str(EXAMPLES / "folder_to_package.py"), str(src), str(ours)])
    theirs = tmp_path / "theirs"
    run([sys.executable, "-m", "papyrus.cli", "convert", str(src), "-o", str(theirs), "--chunk"])

    assert (ours / "sample.md").exists()
    names = lambda d: sorted(p.name for p in d.glob("*.md"))  # noqa: E731
    assert names(ours) == names(theirs) == ["sample.md"]
