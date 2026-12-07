"""The MCP server, driven through the real client/server session.

These call the tools the way an agent does — over a stdio transport with a
real handshake — rather than calling the Python functions directly. That is
the only way to catch a schema the SDK rejects or a return value it cannot
serialise.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")

FIXTURES = Path(__file__).parent / "fixtures"


# Run the server from this checkout, not whichever copy is installed.
# The stub dir hides pytesseract so the missing-extra path is the same on every machine.
_ROOT = Path(__file__).resolve().parents[1]
_ENV = {"PYTHONPATH": os.pathsep.join([str(_ROOT / "tests" / "ocr_stub"), str(_ROOT / "src")])}


def _live_session(extra_env: dict[str, str] | None = None):
    """A live MCP session against `papyrus-mcp` over stdio.

    The session runs on a dedicated thread that owns its event loop, so the
    async context managers are entered and exited by the same task. Driving
    them from the test thread instead trips anyio's cancel-scope check at
    teardown.
    """
    import asyncio
    import threading

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    loop = asyncio.new_event_loop()
    ready = threading.Event()
    state: dict[str, object] = {}
    env = {**_ENV, **(extra_env or {})}

    async def serve():
        params = StdioServerParameters(command=sys.executable, args=["-m", "papyrus.mcp.server"], env=env)
        stop = asyncio.Event()
        state["stop"] = stop
        try:
            async with (
                stdio_client(params) as (read, write),
                ClientSession(read, write) as client,
            ):
                await client.initialize()
                state["client"] = client
                ready.set()
                await stop.wait()
        finally:
            ready.set()

    def run() -> None:
        asyncio.set_event_loop(loop)
        loop.run_until_complete(serve())

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    ready.wait(timeout=30)
    client = state.get("client")
    if client is None:
        pytest.fail("MCP server did not start")

    def submit(coro):
        return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=60)

    class Bridge:
        def result(self, name: str, **arguments):
            return submit(client.call_tool(name, arguments))

        def call(self, name: str, **arguments) -> str:
            result = self.result(name, **arguments)
            return "\n".join(block.text for block in result.content if getattr(block, "text", None))

        def tools(self) -> list[str]:
            return [tool.name for tool in submit(client.list_tools()).tools]

    yield Bridge()

    loop.call_soon_threadsafe(state["stop"].set)
    thread.join(timeout=10)
    loop.close()


@pytest.fixture(scope="module")
def session():
    yield from _live_session()


def test_server_advertises_its_tools(session):
    names = session.tools()
    assert {
        "inspect_document",
        "convert_document",
        "convert_to_file",
        "convert_to_chunks",
        "list_supported_formats",
    } <= set(names)


def test_list_formats_reports_the_1_0_matrix(session):
    output = session.call("list_supported_formats")
    for text in ("PDF (digital)", ".pdf", ".docx", ".xlsx", "Supported", "Audio and video", "Not in 1.0"):
        assert text in output, text
    for internal in ("binary", "unknown", "ole2"):
        assert internal not in output, internal
    assert "Maximum file size" in output


def test_inspect_reports_cost_before_spending_it(session):
    """An agent should be able to decide whether reading is worth it."""
    import json

    payload = json.loads(session.call("inspect_document", path=str(FIXTURES / "sample.pdf")))
    assert payload["format"] == "pdf"
    assert payload["detected_via"] == "magic"
    assert payload["convertible"] is True
    assert payload["approx_tokens"] > 0
    assert payload["reads_in_one_call"] is True
    assert "heading" in payload["structure"]


def test_inspect_sees_through_a_lying_extension(session):
    import json
    import shutil
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        fake = Path(tmp) / "invoice.docx"
        shutil.copy(FIXTURES / "sample.pdf", fake)
        payload = json.loads(session.call("inspect_document", path=str(fake)))
    assert payload["format"] == "pdf"


def test_convert_returns_markdown_an_agent_can_read(session):
    output = session.call("convert_document", path=str(FIXTURES / "sample.docx"))
    assert "## Highlights" in output
    assert "| Metric | 2024 | 2025 |" in output
    assert not output.startswith("---\ntitle:"), "frontmatter is off by default for agents"


def test_convert_paginates_and_says_how_to_continue(session):
    """The footer must contain the literal next call, not a vague hint."""
    path = str(FIXTURES / "hard" / "server.log")
    first = session.call("convert_document", path=path, max_chars=1000)
    assert "offset=" in first
    assert "convert_document" in first

    offset = int(first.split("offset=")[1].split(")")[0])
    second = session.call("convert_document", path=path, offset=offset, max_chars=1000)
    assert second.strip()
    assert second[:200] not in first


def test_convert_surfaces_warnings_to_the_agent(session):
    output = session.call("convert_document", path=str(FIXTURES / "hard" / "scanned.pdf"))
    assert "Papyrus notes" in output
    assert "scanned" in output.lower()


def test_convert_to_file_costs_almost_no_context(session, tmp_path):
    receipt = session.call("convert_to_file", path=str(FIXTURES / "sample.pptx"), output_dir=str(tmp_path))
    assert "Wrote 1 file" in receipt
    assert (tmp_path / "sample.md").exists()
    assert len(receipt) < 400, "receipt should be short by design"


def test_convert_to_file_handles_a_whole_folder(session, tmp_path):
    receipt = session.call("convert_to_file", path=str(FIXTURES), output_dir=str(tmp_path), recursive=False)
    written = list(tmp_path.glob("*.md"))
    assert len(written) >= 16
    assert len({p.name for p in written}) == len(written), "outputs collided"
    assert "Wrote" in receipt


def test_convert_to_file_names_a_folders_outputs_as_the_cli_does(session, tmp_path):
    from typer.testing import CliRunner

    from papyrus.cli import app

    tree = tmp_path / "tree"
    (tree / "sub").mkdir(parents=True)
    for name, text in {
        "sample.csv": "a,b\n1,2\n",
        "sample.txt": "top",
        "sub/sample.txt": "nested",
        "manifest.txt": "not the manifest",
        "con.txt": "a device name",
    }.items():
        (tree / name).write_text(text)

    session.call("convert_to_file", path=str(tree), output_dir=str(tmp_path / "mcp"), recursive=True)
    cli = CliRunner().invoke(app, ["convert", str(tree), "-r", "-q", "-o", str(tmp_path / "cli")])
    assert cli.exit_code == 0, cli.output

    mcp_names = sorted(p.name for p in (tmp_path / "mcp").iterdir())
    assert mcp_names == sorted(p.name for p in (tmp_path / "cli").iterdir())
    assert "sub-sample.md" in mcp_names
    assert {"manifest-document.md", "con_.md"} <= set(mcp_names)


def test_chunks_carry_citations(session):
    import json

    output = session.call("convert_to_chunks", path=str(FIXTURES / "sample.pdf"), chunk_size=400)
    assert "chunks" in output
    body = output.split("\n\n", 1)[1]
    first = json.loads(body.splitlines()[0])
    assert first["heading_path"]
    assert "sha256" in first["source"]


def test_chunks_can_be_written_to_disk(session, tmp_path):
    out = tmp_path / "chunks.jsonl"
    receipt = session.call("convert_to_chunks", path=str(FIXTURES / "sample.pdf"), save_to=str(out))
    assert out.exists()
    assert "Wrote" in receipt
    assert out.read_text().strip()


def _text(result) -> str:
    return "\n".join(block.text for block in result.content if getattr(block, "text", None))


@pytest.mark.parametrize(
    ("tool", "extra"),
    [
        ("convert_document", {}),
        ("inspect_document", {}),
        ("convert_to_chunks", {}),
        ("convert_to_file", None),
    ],
)
def test_a_missing_file_is_a_tool_error_not_a_crash(session, tmp_path, tool, extra):
    arguments = {"output_dir": str(tmp_path)} if extra is None else extra
    result = session.result(tool, path="/nonexistent/nope.pdf", **arguments)
    assert result.is_error
    assert "Not a file" in _text(result) or "Not found" in _text(result)


@pytest.mark.parametrize("tool", ["convert_document", "convert_to_chunks", "convert_to_file"])
def test_an_unsupported_or_broken_file_is_a_tool_error(session, tmp_path, tool):
    legacy = tmp_path / "ancient.doc"
    legacy.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512)
    broken = tmp_path / "broken.docx"
    broken.write_bytes((FIXTURES / "sample.docx").read_bytes()[:300])
    for path, says in ((legacy, "docx"), (broken, "broken.docx")):
        arguments = {"output_dir": str(tmp_path / "out")} if tool == "convert_to_file" else {}
        result = session.result(tool, path=str(path), **arguments)
        assert result.is_error, (tool, path.name)
        assert says in _text(result)


def test_a_batch_with_some_failures_still_succeeds(session, tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / "good.md").write_text("# Fine\n\nBody.\n", encoding="utf-8")
    (folder / "ancient.doc").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512)
    result = session.result("convert_to_file", path=str(folder), output_dir=str(tmp_path / "out"))
    assert not result.is_error
    assert "Wrote 1 file" in _text(result) and "Failed (1)" in _text(result)


def test_an_offset_past_the_end_says_so(session):
    path = str(FIXTURES / "sample.md")
    result = session.result("convert_document", path=path, offset=10_000_000)
    assert not result.is_error
    assert "past the end" in _text(result)


def test_an_unconvertible_file_explains_itself(session, tmp_path):
    import json

    legacy = tmp_path / "ancient.doc"
    legacy.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512)
    payload = json.loads(session.call("inspect_document", path=str(legacy)))
    assert payload["convertible"] is False
    assert "docx" in payload["error"]


def test_ocr_is_opt_in_and_degrades_to_a_warning(session):
    scan = str(FIXTURES / "hard" / "scanned.pdf")
    default = session.call("convert_document", path=scan)
    assert "OCR needs" not in default
    assert "ocr=true" in default  # the scanned-PDF warning names the MCP route
    asked = session.call("convert_document", path=scan, ocr=True)
    assert "Papyrus notes" in asked
    assert "Run locally with OCR" not in asked  # already asked: no hint to ask again
    assert "OCR needs" in asked  # fails if the `ocr` argument is ignored


# ── writing: no silent overwrite ─────────────────────────────────────


def test_convert_to_file_refuses_to_overwrite_without_asking(session, tmp_path):
    existing = tmp_path / "sample.md"
    existing.write_text("keep me", encoding="utf-8")
    receipt = session.call("convert_to_file", path=str(FIXTURES / "sample.pptx"), output_dir=str(tmp_path))
    assert existing.read_text(encoding="utf-8") == "keep me"
    assert "overwrite=true" in receipt
    assert "Wrote 0 file" in receipt

    receipt = session.call(
        "convert_to_file", path=str(FIXTURES / "sample.pptx"), output_dir=str(tmp_path), overwrite=True
    )
    assert "Wrote 1 file" in receipt
    assert existing.read_text(encoding="utf-8") != "keep me"


def test_convert_to_file_never_writes_through_a_dangling_symlink(session, tmp_path):
    outside = tmp_path / "outside.txt"
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "sample.md").symlink_to(outside)
    session.call("convert_to_file", path=str(FIXTURES / "sample.pptx"), output_dir=str(out_dir))
    assert not outside.exists()


def test_save_to_refuses_to_overwrite_without_asking(session, tmp_path):
    out = tmp_path / "chunks.jsonl"
    out.write_text("keep me", encoding="utf-8")
    result = session.result("convert_to_chunks", path=str(FIXTURES / "sample.pdf"), save_to=str(out))
    assert result.is_error
    assert out.read_text(encoding="utf-8") == "keep me"
    receipt = session.call(
        "convert_to_chunks", path=str(FIXTURES / "sample.pdf"), save_to=str(out), overwrite=True
    )
    assert "Wrote" in receipt
    assert out.read_text(encoding="utf-8") != "keep me"


# ── confinement: PAPYRUS_MCP_ROOT ────────────────────────────────────


@pytest.fixture(scope="module")
def jail(tmp_path_factory):
    root = tmp_path_factory.mktemp("jail")
    (root / "docs").mkdir()
    (root / "docs" / "sample.md").write_bytes((FIXTURES / "sample.md").read_bytes())
    outside = tmp_path_factory.mktemp("outside")
    (outside / "secret.md").write_text("# Secret\n\nnot for the agent\n", encoding="utf-8")
    (root / "docs" / "link.md").symlink_to(outside / "secret.md")
    return root, outside


@pytest.fixture(scope="module")
def confined(jail):
    root, _ = jail
    yield from _live_session({"PAPYRUS_MCP_ROOT": str(root)})


def test_confined_server_reads_inside_its_root(confined, jail):
    root, _ = jail
    assert "Body" in confined.call("convert_document", path=str(root / "docs" / "sample.md"))


@pytest.mark.parametrize("tool", ["convert_document", "inspect_document", "convert_to_chunks"])
def test_confined_server_refuses_to_read_outside(confined, jail, tool):
    _, outside = jail
    result = confined.result(tool, path=str(outside / "secret.md"))
    assert result.is_error
    text = "\n".join(block.text for block in result.content if getattr(block, "text", None))
    assert "PAPYRUS_MCP_ROOT" in text
    assert "not for the agent" not in text


def test_confined_server_refuses_symlinks_and_dotdot_out(confined, jail):
    root, _ = jail
    for path in (root / "docs" / "link.md", root / "docs" / ".." / ".." / "x.md", "~/.ssh/id_rsa"):
        result = confined.result("convert_document", path=str(path))
        assert result.is_error, path


def test_confined_server_refuses_to_write_outside(confined, jail):
    root, outside = jail
    result = confined.result(
        "convert_to_file", path=str(root / "docs" / "sample.md"), output_dir=str(outside / "out")
    )
    assert result.is_error
    assert not (outside / "out").exists()
    result = confined.result(
        "convert_to_chunks", path=str(root / "docs" / "sample.md"), save_to=str(outside / "c.jsonl")
    )
    assert result.is_error
    assert not (outside / "c.jsonl").exists()


def test_confined_folder_batch_skips_symlinks_that_leave_the_root(confined, jail):
    root, _ = jail
    receipt = confined.call("convert_to_file", path=str(root / "docs"), output_dir=str(root / "out"))
    assert (root / "out" / "sample.md").exists()
    assert not (root / "out" / "link.md").exists()
    assert "outside PAPYRUS_MCP_ROOT" in receipt


def test_running_the_server_module_gives_no_runtime_warning():
    """`python -m papyrus.mcp.server` must not warn that the module was imported twice."""
    import subprocess

    proc = subprocess.run(
        [sys.executable, "-m", "papyrus.mcp.server"],
        input=b"",
        capture_output=True,
        timeout=60,
        env={**os.environ, **_ENV},
    )
    assert b"RuntimeWarning" not in proc.stderr, proc.stderr.decode(errors="replace")
