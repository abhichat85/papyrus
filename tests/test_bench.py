"""The benchmark harness: tool loaders, the per-tool run, and the report.

The tools themselves (Marker, MinerU, Docling, MarkItDown) are never
installed here; their modules are faked, so what is tested is how the
harness drives them and how it reports what happened, including a tool
that crashes, one that times out and one whose job never produced results.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import signal
import sys
import time
import types
from pathlib import Path

import pytest

BENCH = Path(__file__).resolve().parent.parent / "bench"


def _module(name: str):
    spec = importlib.util.spec_from_file_location(f"bench_{name}", BENCH / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def convert_all():
    return _module("convert_all")


@pytest.fixture
def score():
    return _module("score")


def _fake_modules(monkeypatch, modules: dict[str, dict]) -> None:
    for name, attrs in modules.items():
        module = types.ModuleType(name)
        for key, value in attrs.items():
            setattr(module, key, value)
        monkeypatch.setitem(sys.modules, name, module)


# ── loaders ──────────────────────────────────────────────────────────


def test_every_tool_is_selectable(convert_all):
    assert set(convert_all.TOOLS) == {
        "papyrus",
        "markitdown",
        "docling",
        "marker-fast",
        "marker-balanced",
        "mineru",
    }
    with pytest.raises(SystemExit):
        convert_all.load("nope")


def _fake_marker(monkeypatch) -> dict:
    seen: dict = {}

    class ConfigParser:
        def __init__(self, options):
            seen["options"] = dict(options)

        def generate_config_dict(self):
            return dict(seen["options"])

        def get_processors(self):
            return None

        def get_renderer(self):
            return "marker.renderers.markdown.MarkdownRenderer"

        def get_llm_service(self):
            return None

    class PdfConverter:
        def __init__(self, artifact_dict, processor_list=None, renderer=None, llm_service=None, config=None):
            seen["config"] = config
            seen["llm_service"] = llm_service

        def __call__(self, path):
            seen.setdefault("paths", []).append(path)
            return types.SimpleNamespace(markdown=f"# from {Path(path).name}")

    _fake_modules(
        monkeypatch,
        {
            "marker": {},
            "marker.config": {},
            "marker.config.parser": {"ConfigParser": ConfigParser},
            "marker.converters": {},
            "marker.converters.pdf": {"PdfConverter": PdfConverter},
            "marker.models": {"create_model_dict": lambda: {"m": 1}, "shutdown_models": lambda m: None},
            "marker.output": {"text_from_rendered": lambda r: (r.markdown, "md", {})},
        },
    )
    return seen


@pytest.mark.parametrize(("tool", "mode"), [("marker-fast", "fast"), ("marker-balanced", "balanced")])
def test_marker_loaders_select_their_mode(convert_all, monkeypatch, tool, mode):
    seen = _fake_marker(monkeypatch)
    run = convert_all.load(tool)
    assert run(Path("paper.pdf")) == "# from paper.pdf"
    assert seen["config"]["mode"] == mode
    assert seen["config"]["output_format"] == "markdown"
    # No LLM service: Marker's optional LLM pass is a hosted model, not this method.
    assert not seen["config"].get("use_llm")
    assert seen["llm_service"] is None


def test_mineru_loader_uses_the_basic_tier(convert_all, monkeypatch):
    seen: dict = {}

    class MinerUParser:
        def __init__(self, tier, **kwargs):
            seen["tier"] = tier

        def parse(self, path):
            return types.SimpleNamespace(markdown=lambda: f"# {Path(path).stem}")

    _fake_modules(monkeypatch, {"mineru": {}, "mineru.parser": {"MinerUParser": MinerUParser}})
    run = convert_all.load("mineru")
    assert run(Path("scan.pdf")) == "# scan"
    assert seen["tier"] == "basic"


def test_formats_a_tool_does_not_accept_are_not_attempted(convert_all):
    accepts = convert_all.accepts
    for tool in convert_all.TOOLS:
        assert accepts(tool, Path("a.pdf")), tool
    assert accepts("papyrus", Path("a.ipynb"))
    assert accepts("marker-fast", Path("a.docx")) and accepts("marker-balanced", Path("a.epub"))
    assert not accepts("marker-fast", Path("a.ipynb")) and not accepts("marker-fast", Path("a.csv"))
    assert not accepts("mineru", Path("a.docx")) and not accepts("mineru", Path("a.html"))


def test_versions_come_from_the_installed_distribution(convert_all):
    assert convert_all.DISTRIBUTION["papyrus"] == "papyrus-engine"
    assert (
        convert_all.DISTRIBUTION["marker-fast"] == convert_all.DISTRIBUTION["marker-balanced"] == "marker-pdf"
    )
    assert convert_all.DISTRIBUTION["mineru"] == "mineru"


# ── a run ────────────────────────────────────────────────────────────


def _corpus(tmp_path: Path, names: dict[str, int] | None = None) -> Path:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    names = names or {"small.docx": 1, "paper.pdf": 10, "notes.ipynb": 2, "slow.pdf": 20, "broken.pdf": 30}
    for name, size in names.items():
        (corpus / name).write_bytes(b"x" * size)
    return corpus


@pytest.fixture
def fast_limits(convert_all, monkeypatch):
    """Short limits, so a stuck or slow fake costs a second or two."""
    monkeypatch.setattr(convert_all, "TIME_LIMIT_S", 1)
    monkeypatch.setattr(convert_all, "GRACE_S", 1)
    monkeypatch.setattr(convert_all, "LOAD_LIMIT_S", 1)
    monkeypatch.setattr(convert_all, "_version", lambda t: "9.9")


def _run(convert_all, monkeypatch, tmp_path, tool, fake_run, names=None, loader=None) -> dict:
    """A run with `fake_run` as the tool. The worker is a forked process, so it sees these patches."""
    monkeypatch.setattr(convert_all, "load", loader or (lambda t: fake_run))
    corpus = _corpus(tmp_path, names)
    monkeypatch.setattr(sys, "argv", ["convert_all.py", tool, str(corpus), str(tmp_path / "out")])
    convert_all.main()
    return json.loads((tmp_path / "out" / tool / "results.json").read_text())


def _files(data: dict) -> dict[str, dict]:
    return {f["name"]: f for f in data["files"]}


def test_a_run_records_output_errors_timeouts_and_formats_not_accepted(
    convert_all, monkeypatch, tmp_path, fast_limits
):
    log = tmp_path / "calls.txt"  # the fake runs in the worker process, so it reports through a file

    def fake(path: Path) -> str:
        with log.open("a") as handle:
            handle.write(path.name + "\n")
        if path.name == "broken.pdf":
            raise ValueError("bad xref")
        if path.name == "slow.pdf":
            time.sleep(3)
        return f"# {path.stem}"

    data = _run(convert_all, monkeypatch, tmp_path, "marker-fast", fake)
    files = _files(data)
    calls = log.read_text().split()

    assert data["tool"] == "marker-fast" and data["version"] == "9.9" and data["complete"]
    assert data["mode"] == "fast" and data["in_progress"] is None
    assert data["time_limit_s"] == 1
    assert data["runner"]["cores"] >= 1 and data["runner"]["cpu"]
    # Warm-up on the smallest PDF the tool accepts, untimed, then every file.
    assert calls[0] == "paper.pdf"
    assert "notes.ipynb" not in calls

    assert files["paper.pdf"]["ok"] and files["paper.pdf"]["seconds"] is not None
    assert files["broken.pdf"]["error"] == "ValueError: bad xref" and not files["broken.pdf"]["ok"]
    assert files["slow.pdf"]["error"] == "timeout after 1s" and not files["slow.pdf"]["ok"]
    assert files["notes.ipynb"]["status"] == "n/a" and not files["notes.ipynb"]["ok"]
    assert files["paper.pdf"]["status"] == "ok"
    assert files["broken.pdf"]["status"] == "error"
    assert files["slow.pdf"]["status"] == "timeout"
    assert data["restarts"] == 0  # the alarm handled the slow file; the worker lived
    assert (tmp_path / "out" / "marker-fast" / "paper.pdf.md").read_text() == "# paper"


def test_a_timeout_swallowed_by_the_tool_still_counts(convert_all, monkeypatch, tmp_path, fast_limits):
    """A tool that catches every exception can't hide a document that ran past the limit."""

    def fake(path: Path) -> str:
        if path.name == "slow.pdf":
            # What a bare `except:` in a tool would do.
            with contextlib.suppress(BaseException):
                time.sleep(3)
            time.sleep(0.2)
        return "# ok"

    files = _files(_run(convert_all, monkeypatch, tmp_path, "papyrus", fake))
    assert files["slow.pdf"]["status"] == "timeout"


def test_a_tool_stuck_where_the_alarm_cant_reach_is_killed_and_the_run_goes_on(
    convert_all, monkeypatch, tmp_path, fast_limits
):
    """Stuck in native code, the alarm never fires: the parent kills and restarts the worker."""

    def fake(path: Path) -> str:
        if path.name == "b-hang.pdf":
            os.kill(os.getpid(), signal.SIGSTOP)  # stopped: no signal handler will ever run
        return f"# {path.stem}"

    names = {"a-first.pdf": 1, "b-hang.pdf": 5, "c-after.pdf": 5}
    data = _run(convert_all, monkeypatch, tmp_path, "papyrus", fake, names)
    files = _files(data)
    assert files["b-hang.pdf"]["status"] == "timeout"
    assert files["b-hang.pdf"]["error"].startswith("timeout: worker killed after 2s")
    assert files["a-first.pdf"]["ok"] and files["c-after.pdf"]["ok"]
    assert data["restarts"] == 1 and data["complete"]


def test_a_worker_that_dies_mid_file_fails_that_file_and_is_restarted(
    convert_all, monkeypatch, tmp_path, fast_limits
):
    def fake(path: Path) -> str:
        if path.name == "b-crash.pdf":
            os._exit(3)  # as a segfault or the OOM killer would end it: no exception, no cleanup
        return f"# {path.stem}"

    names = {"a-first.pdf": 1, "b-crash.pdf": 5, "c-after.pdf": 5}
    data = _run(convert_all, monkeypatch, tmp_path, "papyrus", fake, names)
    files = _files(data)
    assert files["b-crash.pdf"]["status"] == "error"
    assert files["b-crash.pdf"]["error"] == "worker crashed (exit code 3)"
    assert files["c-after.pdf"]["ok"] and data["restarts"] == 1


def test_a_converter_calling_sys_exit_fails_one_file_only(convert_all, monkeypatch, tmp_path, fast_limits):
    def fake(path: Path) -> str:
        if path.name == "b-exit.pdf":
            sys.exit(2)
        return f"# {path.stem}"

    names = {"a-first.pdf": 1, "b-exit.pdf": 5, "c-after.pdf": 5}
    data = _run(convert_all, monkeypatch, tmp_path, "papyrus", fake, names)
    files = _files(data)
    assert files["b-exit.pdf"]["error"] == "SystemExit: exit code 2"
    assert files["c-after.pdf"]["ok"] and data["restarts"] == 0


def test_the_file_in_progress_is_named_before_it_starts(convert_all, monkeypatch, tmp_path, fast_limits):
    """If the whole job is killed mid-file, results.json still says which file it was on."""
    out = tmp_path / "out" / "papyrus"
    seen = tmp_path / "seen.txt"

    def fake(path: Path) -> str:
        if (out / "results.json").exists():
            with seen.open("a") as handle:
                handle.write(f"{path.name}={json.loads((out / 'results.json').read_text())['in_progress']}\n")
        return "# ok"

    names = {"a.docx": 1, "b.pdf": 2}
    data = _run(convert_all, monkeypatch, tmp_path, "papyrus", fake, names)
    assert "b.pdf=b.pdf" in seen.read_text().split()
    assert data["in_progress"] is None


def _assert_every_file_failed_to_load(tmp_path: Path, tool: str, startswith: str) -> dict:
    data = json.loads((tmp_path / "out" / tool / "results.json").read_text())
    assert data["complete"] and data["load_error"].startswith(startswith), data["load_error"]
    accepted = [f for f in data["files"] if f["status"] != "n/a"]
    assert accepted and all(f["status"] == "error" and "failed to load" in f["error"] for f in accepted)
    return data


def test_a_tool_that_fails_to_load_still_reports_every_file(convert_all, monkeypatch, tmp_path, fast_limits):
    def broken(tool):
        raise ModuleNotFoundError("No module named 'marker'")

    monkeypatch.setattr(convert_all, "load", broken)
    monkeypatch.setattr(
        sys, "argv", ["convert_all.py", "marker-balanced", str(_corpus(tmp_path)), str(tmp_path / "out")]
    )
    assert convert_all.main() == 1
    data = _assert_every_file_failed_to_load(tmp_path, "marker-balanced", "ModuleNotFoundError")
    assert len([f for f in data["files"] if f["status"] != "n/a"]) == 4
    assert (tmp_path / "out" / "marker-balanced" / "load.error.txt").exists()


def test_a_loader_calling_sys_exit_is_a_load_error(convert_all, monkeypatch, tmp_path, fast_limits):
    def exits(tool):
        sys.exit(2)  # as a CLI-style entry point (click's Exit included) might

    _run(convert_all, monkeypatch, tmp_path, "papyrus", None, loader=exits)
    _assert_every_file_failed_to_load(tmp_path, "papyrus", "SystemExit: exit code 2")


def test_a_load_past_its_limit_is_a_load_error(convert_all, monkeypatch, tmp_path, fast_limits):
    def slow(tool):
        time.sleep(5)

    _run(convert_all, monkeypatch, tmp_path, "papyrus", None, loader=slow)
    _assert_every_file_failed_to_load(tmp_path, "papyrus", "load timed out after 1s")


def test_a_load_stuck_where_the_alarm_cant_reach_is_killed(convert_all, monkeypatch, tmp_path, fast_limits):
    def stuck(tool):
        os.kill(os.getpid(), signal.SIGSTOP)

    _run(convert_all, monkeypatch, tmp_path, "papyrus", None, loader=stuck)
    _assert_every_file_failed_to_load(tmp_path, "papyrus", "load timed out: worker killed after 2s")


# ── the report ───────────────────────────────────────────────────────

TOOLS = ["papyrus", "markitdown", "docling", "marker-fast", "marker-balanced", "mineru"]
SCANNED_TRUTH = "Please supply the Senate Judiciary Committee with all statistics"


def _write_run(out: Path, tool: str, version: str, files: list[dict], outputs: dict[str, str], **extra):
    folder = out / f"bench-{tool}"  # the report job's artifact folders, not named after the tool
    folder.mkdir(parents=True)
    for name, markdown in outputs.items():
        (folder / f"{name}.md").write_text(markdown)
    runner = {"cpu": "AMD EPYC 7763 64-Core Processor", "cores": 4, "memory_gb": 15.6, "os": "Linux"}
    data = {"tool": tool, "version": version, "files": files, "complete": True, "runner": runner, **extra}
    (folder / "results.json").write_text(json.dumps(data))


def _ok(name: str, seconds: float) -> dict:
    return {"name": name, "ok": True, "status": "ok", "seconds": seconds, "error": None}


REPORT_MANIFEST = {
    "documents": [
        {"name": "paper.pdf", "kind": "pdf"},
        {"name": "form.pdf", "kind": "pdf"},
        {"name": "scan.pdf", "kind": "pdf", "scanned": True, "truth": SCANNED_TRUTH},
        {"name": "page.html", "kind": "html"},
        {"name": "missing.docx", "kind": "docx"},
    ]
}


@pytest.fixture
def report(score, tmp_path, monkeypatch):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for name in ("paper.pdf", "form.pdf", "scan.pdf"):
        (corpus / name).write_bytes(b"%PDF-1.4 fake")
    (corpus / "page.html").write_text(
        "<html><body><h1>Title</h1><p>alpha beta gamma</p><table><tr><td>x1</td></tr></table></body></html>"
    )
    pages = {"paper.pdf": 10, "form.pdf": 2, "scan.pdf": 1}
    monkeypatch.setattr(score, "pdf_pages", lambda path: pages[path.name])
    monkeypatch.setattr(
        score,
        "_pdf",
        lambda path: {"text": "one two three four", "headings": ["Introduction"], "cells": None},
    )
    manifest = REPORT_MANIFEST
    out = tmp_path / "out"
    good = "# Introduction\n\none two three four\n"
    html = "# Title\n\nalpha beta gamma\n\n| x1 |\n|---|\n"
    scan_text = "Please supply the Senate Judiciary Committee with all statistics"
    _write_run(
        out,
        "papyrus",
        "0.1.0",
        [
            _ok("paper.pdf", 2.0),
            _ok("form.pdf", 0.4),
            {"name": "scan.pdf", "ok": False, "status": "error", "seconds": 0.1, "error": "empty output"},
            _ok("page.html", 0.01),
        ],
        {"paper.pdf": good, "form.pdf": good, "page.html": html},
        commit="abc1234",
    )
    _write_run(
        out,
        "docling",
        "2.156.0",
        [_ok("paper.pdf", 20.0), _ok("form.pdf", 4.0), _ok("scan.pdf", 9.0), _ok("page.html", 0.2)],
        {"paper.pdf": good, "form.pdf": good, "scan.pdf": scan_text, "page.html": html},
    )
    # Marker fast: one document past the time limit.
    _write_run(
        out,
        "marker-fast",
        "2.2.1",
        [
            _ok("paper.pdf", 30.0),
            {
                "name": "form.pdf",
                "ok": False,
                "status": "timeout",
                "seconds": None,
                "error": "timeout after 300s",
            },
            _ok("scan.pdf", 5.0),
            _ok("page.html", 1.0),
        ],
        {"paper.pdf": good, "scan.pdf": scan_text, "page.html": html},
        mode="fast",
    )
    # Marker balanced: crashed on every file.
    crash = "RuntimeError: llama-server binary not found"
    _write_run(
        out,
        "marker-balanced",
        "2.2.1",
        [
            {"name": n, "ok": False, "status": "error", "seconds": 0.5, "error": crash}
            for n in ("paper.pdf", "form.pdf", "scan.pdf", "page.html")
        ],
        {},
        mode="balanced",
    )
    # MinerU basic: PDFs only, HTML not accepted.
    _write_run(
        out,
        "mineru",
        "4.3.0",
        [
            _ok("paper.pdf", 40.0),
            _ok("form.pdf", 8.0),
            _ok("scan.pdf", 6.0),
            {"name": "page.html", "ok": False, "status": "n/a", "seconds": None, "error": "not accepted"},
        ],
        {"paper.pdf": good, "form.pdf": good, "scan.pdf": scan_text},
        mode="basic",
    )
    # MarkItDown: no results at all (its job failed before writing any).
    text, data = score.build(corpus, out, expect=TOOLS, manifest=manifest, details_link="results/report.md")
    return text, data


def _table_rows(text: str, label: str) -> list[str]:
    line = next((ln for ln in text.splitlines() if ln.startswith(f"| {label} |")), None)
    assert line is not None, f"no row {label!r}"
    return [c.replace("**", "").strip() for c in line.split("|")[2:-1]]


def test_report_has_a_column_for_every_tool_in_order(report):
    text, data = report
    header = next(ln for ln in text.splitlines() if ln.startswith("| |"))
    labels = [
        "Papyrus",
        "MarkItDown",
        "Docling",
        "Marker 2.2.1 fast",
        "Marker 2.2.1 balanced",
        "MinerU 4.3.0 basic",
    ]
    positions = [header.find(label) for label in labels]
    assert all(p > 0 for p in positions) and positions == sorted(positions), header
    assert list(data["tools"]) == TOOLS


def test_a_tool_with_no_results_still_appears_with_its_failure(report):
    text, data = report
    assert data["tools"]["markitdown"]["status"] == "no results"
    assert _table_rows(text, "converted (of 4 real documents)")[1] == "0"
    failures = text.split("## Failures and timeouts", 1)[1]
    assert "MarkItDown" in failures and "no results" in failures


def test_crashes_and_timeouts_are_listed(report):
    text, _ = report
    failures = text.split("## Failures and timeouts", 1)[1].split("\n## ", 1)[0]
    assert "llama-server binary not found" in failures
    assert failures.count("llama-server binary not found") == 1  # one line for a tool that failed every file
    assert "4 of 4" in failures
    assert "form.pdf" in failures and "timeout after 300s" in failures
    assert "scan.pdf" in failures and "empty output" in failures
    converted = _table_rows(text, "converted (of 4 real documents)")
    assert converted[4] == "0"  # Marker balanced, crashed everywhere, is in the table
    assert converted[5] == "3 of 3 accepted"  # MinerU, HTML not accepted
    timeouts = _table_rows(text, "failures / timeouts")
    assert timeouts[3] == "0 / 1" and timeouts[4] == "4 / 0"


def test_missing_corpus_documents_are_reported(report):
    text, _ = report
    assert "missing.docx" in text.split("## Failures and timeouts", 1)[1]


def test_scanned_row_is_its_own_row_and_not_in_the_pdf_rows(report):
    text, data = report
    scanned = _table_rows(text, "**Scanned PDF** (1) text recall of a hand-transcribed passage")
    assert scanned[0].startswith("✗")  # Papyrus without OCR: its known weakness, shown
    assert scanned[2] == "100%" and scanned[5] == "100%"
    assert scanned[1] == "—"  # no results
    # Digital PDFs are counted apart, so "seconds for all N PDFs" stays the same set of files.
    assert _table_rows(text, "**PDF** (2) text recall")[0] == "100%"
    secs = _table_rows(text, "seconds for all 2 PDFs")
    assert secs[0] == "2.4" and secs[2] == "24.0"
    assert secs[3].startswith("—")  # Marker fast timed out on one PDF: no total
    doc = next(d for d in data["documents"] if d["name"] == "scan.pdf")
    assert doc["family"] == "scanned" and doc["pages"] == 1


def test_seconds_per_page_for_pdfs(report):
    text, _ = report
    per_page = _table_rows(text, "seconds per PDF page")
    assert per_page[0] == "0.20"  # (2.0 + 0.4) / 12 pages
    assert per_page[2] == "2.00"  # (20 + 4) / 12
    assert per_page[5] == "4.00"  # (40 + 8) / 12
    section = text.split("## Seconds per page", 1)[1].split("\n## ", 1)[0]
    assert "PROFILE.md" in section
    assert "| paper.pdf | 10 |" in section


def test_versions_runner_and_modes_are_stated(report):
    text, data = report
    assert "AMD EPYC 7763 64-Core Processor" in text and "4 cores" in text
    assert "0.1.0" in text and "2.156.0" in text and "4.3.0" in text
    assert "abc1234" in text
    assert data["tools"]["mineru"]["mode"] == "basic"
    assert data["tools"]["marker-fast"]["runner"]["cores"] == 4


def test_the_report_calls_the_ratios_fair_only_when_every_cpu_matches(score, report):
    text, data = report
    assert "same runner type, so the ratios are fair" in text
    assert "across different CPUs" not in text

    data["tools"]["mineru"]["runner"] = {**data["tools"]["mineru"]["runner"], "cpu": "AMD EPYC 9V45 96-Core"}
    text = score.render(data)
    assert "ratios are fair" not in text and "same runner type" not in text
    assert "Speed comparisons are across different CPUs" in text
    assert "GitHub assigned each job its own machine" in text
    assert "MinerU basic on AMD EPYC 9V45 96-Core" in text or "on AMD EPYC 9V45 96-Core" in text


def test_ai_assisted_tools_are_a_separate_note_outside_the_tables(report):
    text, _ = report
    note = text.split("## A different category", 1)
    assert len(note) == 2, "the note is missing"
    for name in ("LlamaParse", "Reducto", "Mistral OCR"):
        assert name in note[1]
        assert name not in note[0]
    for line in text.splitlines():
        if line.startswith("|"):
            assert "LlamaParse" not in line and "Reducto" not in line and "Mistral" not in line


def test_formats_a_tool_does_not_accept_show_na(report):
    text, _ = report
    html = _table_rows(text, "**HTML** (1) text / headings / cells")
    assert html[5] == "n/a"
    assert html[0] == "100 / 100 / 100%"


def test_report_files_are_written(score, report, tmp_path, monkeypatch):
    out = tmp_path / "out"
    target = tmp_path / "site"
    monkeypatch.setattr(score, "load_manifest", lambda path=None: {"documents": []})
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "score.py",
            str(tmp_path / "corpus"),
            str(out),
            str(target / "RESULTS.md"),
            "--json",
            str(target / "results" / "results.json"),
            "--details",
            str(target / "results" / "report.md"),
            "--expect",
            ",".join(TOOLS),
        ],
    )
    assert score.main() == 0
    results = (target / "RESULTS.md").read_text()
    assert results.startswith("# ")
    assert "results/report.md" in results
    details = (target / "results" / "report.md").read_text()
    assert "| page.html |" in details
    data = json.loads((target / "results" / "results.json").read_text())
    assert set(data) >= {"tools", "documents"}


# ── the corpus, the pins and the workflow ────────────────────────────

ROOT = BENCH.parent


def test_the_corpus_has_one_scanned_pdf_with_its_source_licence_and_truth():
    documents = json.loads((BENCH / "corpus.json").read_text())["documents"]
    scanned = [d for d in documents if d.get("scanned")]
    assert len(scanned) == 1
    doc = scanned[0]
    assert doc["name"].endswith(".pdf") and doc["url"].startswith("https://")
    assert "public domain" in doc["licence"].lower()
    assert doc["source"] and len(doc["truth"].split()) >= 50


def test_every_tool_but_papyrus_is_pinned(score):
    for name in ("markitdown", "docling", "marker", "mineru"):
        lines = (BENCH / "requirements" / f"{name}.txt").read_text().splitlines()
        pins = [ln for ln in lines if ln and not ln.startswith(("#", "-"))]
        assert pins and all("==" in ln for ln in pins), name
    assert score.pinned_version("marker-balanced") == score.pinned_version("marker-fast")
    assert score.pinned_version("mineru") and score.pinned_version("markitdown")
    assert score.pinned_version("papyrus") is None  # installed from the repository itself


def test_the_workflow_runs_every_tool_on_the_same_runner_and_always_reports():
    yaml = pytest.importorskip("yaml")
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "bench.yml").read_text())
    triggers = workflow.get("on", workflow.get(True))
    assert set(triggers) == {"workflow_dispatch"}  # run by hand only
    jobs = workflow["jobs"]

    convert = jobs["convert"]
    tools = [entry["tool"] for entry in convert["strategy"]["matrix"]["include"]]
    assert tools == TOOLS
    assert convert["runs-on"] == "ubuntu-latest" and convert["strategy"]["fail-fast"] is False
    assert convert["continue-on-error"] is True and convert["timeout-minutes"] >= 120
    steps = convert["steps"]
    run_step = next(s for s in steps if "convert_all.py" in s.get("run", ""))
    # The conversion step has its own limit, so the upload after it still runs.
    assert run_step.get("timeout-minutes")
    # Installing and downloading weights are bounded too, and the llama.cpp binary is checked.
    for word in ('pip" install', "models download"):
        step = next(s for s in steps if word in s.get("run", ""))
        assert step.get("timeout-minutes") == 30, word
    llama = next(s for s in steps if "llama.cpp" in s.get("name", ""))
    assert len(llama["env"]["LLAMA_CPP_SHA256"]) == 64 and "sha256sum --check" in llama["run"]
    total = sum(s.get("timeout-minutes", 0) for s in steps)
    assert convert["timeout-minutes"] >= total, "the job limit must leave room for every step's own"
    upload = next(s for s in steps if "upload-artifact" in s.get("uses", ""))
    assert upload["if"] == "always()"
    assert any("lscpu" in s.get("run", "") for s in steps)

    report = jobs["report"]
    assert report["if"] == "always()" and "convert" in report["needs"]
    report_run = " ".join(s.get("run", "") for s in report["steps"])
    assert "score.py" in report_run and "--expect" in report_run
    assert "RESULTS.md" in report_run and "results.json" in report_run
    assert any("upload-artifact" in s.get("uses", "") for s in report["steps"])


def test_a_job_killed_mid_file_names_the_file_it_hung_on(score, tmp_path, monkeypatch):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for name in ("a.html", "b.html", "c.html"):
        (corpus / name).write_text("<html><body><p>words here</p></body></html>")
    out = tmp_path / "out"
    _write_run(out, "docling", "2.156.0", [_ok("a.html", 0.1)], {"a.html": "words here"})
    results = out / "bench-docling" / "results.json"
    data = json.loads(results.read_text())
    data.update(complete=False, in_progress="b.html")
    results.write_text(json.dumps(data))

    text, scored = score.build(corpus, out, expect=["docling"], manifest={"documents": []})
    entries = {d["name"]: d["tools"]["docling"] for d in scored["documents"]}
    assert entries["b.html"]["status"] == "timeout"
    assert "killed while converting" in entries["b.html"]["error"]
    assert entries["c.html"]["status"] == "not run"
    failures = text.split("## Failures and timeouts", 1)[1]
    assert "b.html" in failures and "c.html" in failures


def test_the_report_links_the_hand_written_analysis(report):
    text, _ = report
    assert "[`ANALYSIS.md`](ANALYSIS.md)" in text
    method = text.split("## Method", 1)[1].split("\n## Reproduce", 1)[0]
    assert (
        "ANALYSIS.md" in method.split("## Caveats", 1)[0]
        and "ANALYSIS.md" in method.split("## Caveats", 1)[1]
    )
    assert (BENCH / "ANALYSIS.md").exists()


def test_the_results_json_defaults_to_results_json(score, report, tmp_path, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setattr(score, "load_manifest", lambda path=None: {"documents": []})
    monkeypatch.setattr(sys, "argv", ["score.py", str(tmp_path / "corpus"), str(out)])
    assert score.main() == 0
    assert (out / "results.json").exists() and not (out / "scores.json").exists()


# ── where a failure was raised ───────────────────────────────────────


def test_an_error_inside_the_tool_records_where_and_is_not_the_harness(
    convert_all, monkeypatch, tmp_path, fast_limits
):
    def tool_internals(path):
        raise TypeError("'NoneType' object is not iterable")

    _fake_modules(monkeypatch, {"faketool": {"convert": tool_internals}})

    def fake(path: Path) -> str:
        return sys.modules["faketool"].convert(path)

    data = _run(convert_all, monkeypatch, tmp_path, "marker-fast", fake)
    record = _files(data)["broken.pdf"]
    assert record["where"].startswith("tests/test_bench.py:") and record["where"].endswith(
        "in tool_internals"
    )
    assert record["harness"] is False
    assert "tool_internals" in record["trace"] and len(record["trace"]) <= 600


def test_an_error_raised_in_convert_all_is_marked_as_the_harness(
    convert_all, monkeypatch, tmp_path, fast_limits
):
    # A function compiled with convert_all's own file name, standing in for a bug in its loader code.
    ns: dict = {}
    source = "def run_in_harness(path):\n    return [x for x in None]\n"
    exec(compile(source, convert_all.__file__, "exec"), ns)
    run_in_harness = ns["run_in_harness"]
    data = _run(convert_all, monkeypatch, tmp_path, "marker-fast", run_in_harness)
    record = _files(data)["broken.pdf"]
    assert record["harness"] is True and "convert_all.py" in record["where"]


def test_a_load_error_records_where(convert_all, monkeypatch, tmp_path, fast_limits):
    def broken(tool):
        raise ModuleNotFoundError("No module named 'marker'")

    _run(convert_all, monkeypatch, tmp_path, "papyrus", None, loader=broken)
    data = json.loads((tmp_path / "out" / "papyrus" / "results.json").read_text())
    assert data["load_error_where"].endswith("in broken") and data["load_error_harness"] is False
    assert data["load_error_trace"]


def test_the_report_warns_about_failures_raised_in_the_harness(report, score):
    text, data = report
    assert "raised in bench/convert_all.py" not in text
    data["tools"]["markitdown"]["load_error_harness"] = False
    doc = next(d for d in data["documents"] if not d["fuzz"] and d["tools"]["mineru"]["status"] != "n/a")
    entry = doc["tools"]["mineru"]
    entry.update(
        ok=False, status="error", error="TypeError: boom", where="bench/convert_all.py:9 in run", harness=True
    )
    out = score.render(data)
    assert "1 failure was raised in bench/convert_all.py (our benchmark runner), not in the tool" in out
    assert out.index("raised in bench/convert_all.py") < out.index("| ")
    assert "bench/convert_all.py:9 in run" in out.split("## Failures and timeouts", 1)[1]


def test_torch_and_torchvision_pins_are_a_matching_pair():
    pairing = {"0.29": "2.14"}  # torchvision minor -> the torch minor it is built for
    for path in sorted((BENCH / "requirements").glob("*.txt")):
        pins = dict(
            line.split("==", 1)
            for line in path.read_text().splitlines()
            if line.split("==")[0] in ("torch", "torchvision") and "==" in line
        )
        if path.name == "docling.txt":
            assert {"torch", "torchvision"} <= set(pins), "docling.txt must pin both"
        if "torchvision" in pins:
            assert "torch" in pins, f"{path.name} pins torchvision without torch"
            vision = ".".join(pins["torchvision"].split(".")[:2])
            assert pairing.get(vision) == ".".join(pins["torch"].split(".")[:2]), path.name


def test_the_report_counts_a_harness_load_error(report, score):
    _text, data = report
    info = data["tools"]["mineru"]
    info.update(
        load_error="TypeError: x", load_error_where="bench/convert_all.py:5 in load", load_error_harness=True
    )
    out = score.render(data)
    assert "1 failure was raised in bench/convert_all.py" in out
    assert "bench/convert_all.py:5 in load" in out.split("## Failures and timeouts", 1)[1]


def test_a_load_timeout_records_the_interrupted_frame(convert_all, monkeypatch, tmp_path, fast_limits):
    def slow_load(tool):
        time.sleep(5)

    _run(convert_all, monkeypatch, tmp_path, "papyrus", None, loader=slow_load)
    data = json.loads((tmp_path / "out" / "papyrus" / "results.json").read_text())
    assert data["load_error"].startswith("load timed out")
    assert data["load_error_where"].endswith("in slow_load"), data["load_error_where"]
    assert data["load_error_harness"] is False


def test_a_load_error_during_a_restart_is_recorded_on_the_files(
    convert_all, monkeypatch, tmp_path, fast_limits
):
    calls = {"n": 0}

    def flaky(tool):
        calls["n"] += 1  # forked workers each see their own copy, so count via a file
        marker = tmp_path / "loaded"
        if marker.exists():
            raise RuntimeError("cannot reload")
        marker.write_text("x")

        def run(path):
            if path.name == "slow.pdf":
                os._exit(1)  # kill the worker so it is restarted
            return "# ok"

        return run

    data = _run(convert_all, monkeypatch, tmp_path, "marker-fast", None, loader=flaky)
    failed = [f for f in data["files"] if "could not be restarted" in (f["error"] or "")]
    assert failed
    assert all(f["where"].endswith("in flaky") and f["harness"] is False for f in failed)


def test_no_bench_script_shadows_a_standard_library_module():
    # `python bench/convert_all.py` puts bench/ first on sys.path, so a script
    # named after a stdlib module replaces it for every tool. bench/profile.py
    # did exactly that: torch's `import cProfile` found it instead of `profile`,
    # and Docling failed every PDF on the runner.
    bench = Path(__file__).resolve().parent.parent / "bench"
    clashes = sorted(p.name for p in bench.glob("*.py") if p.stem in sys.stdlib_module_names)
    assert clashes == [], f"rename these bench scripts: {clashes}"


def test_word_truth_keeps_every_distinct_cell_and_counts_a_merged_cell_once(score, tmp_path):
    """Merged cells were deduplicated by id() of a transient lxml proxy; ids are reused once a
    row's proxies are freed, so distinct cells in later rows were dropped at random."""
    import docx

    document = docx.Document()
    table = document.add_table(rows=60, cols=3)
    for r, row in enumerate(table.rows):
        for c, cell in enumerate(row.cells):
            cell.text = f"r{r}c{c}"
    table.cell(0, 0).merge(table.cell(0, 1)).text = "merged"
    path = tmp_path / "t.docx"
    document.save(str(path))

    expected = ["merged", "r0c2"] + [f"r{r}c{c}" for r in range(1, 60) for c in range(3)]
    for _ in range(5):
        assert score._docx(path)["cells"] == expected


def test_bold_goes_only_to_tools_that_converted_every_document_the_row_covers(report, score):
    _text, data = report
    tools = list(data["tools"])
    scored = [d for d in data["documents"] if not d["fuzz"] and d["family"] != "scanned"]
    for d in scored:
        for t in tools:
            entry = d["tools"][t]
            if entry["ok"] and entry.get("text_recall") is not None:
                entry["text_recall"] = 1.0 if t == "docling" else 0.5
    failing = next(d for d in scored if d["tools"]["docling"]["status"] != "n/a")
    failing["tools"]["docling"].update(ok=False, status="timeout", error="timeout after 300s")

    row = next(ln for ln in score.render(data).splitlines() if ln.startswith("| text recall |"))
    cells = dict(zip(tools, [c.strip() for c in row.strip("|").split("|")[1:]], strict=True))
    assert cells["docling"] == "100%"  # the highest figure, but it missed a document
    assert "**" in cells["papyrus"]


# ── speed against Papyrus on the same machine ────────────────────────

SAME_MACHINE_ROW = "median time vs Papyrus, same machine (Papyrus = 1×)"
SAME_MACHINE_SECTION = "## Speed against Papyrus on the same machine"


def _write_reference(out: Path, tool: str, files: list[dict], cpu: str | None = None) -> Path:
    """The Papyrus run a tool's job made after the tool, on the same machine, inside its artifact."""
    folder = out / f"bench-{tool}" / "papyrus-reference" / "papyrus"
    folder.mkdir(parents=True)
    tool_run = json.loads((out / f"bench-{tool}" / "results.json").read_text())
    runner = dict(tool_run["runner"])
    if cpu is not None:
        runner["cpu"] = cpu
    data = {"tool": "papyrus", "version": "0.1.0", "files": files, "complete": True, "runner": runner}
    (folder / "results.json").write_text(json.dumps(data))
    return folder


def _set_cpu(out: Path, tool: str, cpu: str) -> None:
    path = out / f"bench-{tool}" / "results.json"
    data = json.loads(path.read_text())
    data["runner"]["cpu"] = cpu
    path.write_text(json.dumps(data))


def _failed(name: str) -> dict:
    return {"name": name, "ok": False, "status": "error", "seconds": 0.1, "error": "empty output"}


#: Papyrus on each tool's machine. Each converts a document its tool did not (or misses one it
#: did), so a ratio taken over anything but the documents both converted comes out different.
REFERENCES = {
    # Docling converted all four; the reference fails the scan. Matched: paper, form, page.
    "docling": [_ok("paper.pdf", 2.0), _ok("form.pdf", 0.5), _failed("scan.pdf"), _ok("page.html", 0.01)],
    # Marker fast timed out on form.pdf, which the reference converted. Matched: paper, page.
    "marker-fast": [_ok("paper.pdf", 3.0), _ok("form.pdf", 0.5), _failed("scan.pdf"), _ok("page.html", 0.01)],
    # MinerU does not accept HTML. Matched: paper, form.
    "mineru": [_ok("paper.pdf", 2.0), _ok("form.pdf", 0.4), _failed("scan.pdf"), _ok("page.html", 0.01)],
    # Marker balanced converted nothing, so nothing is matched.
    "marker-balanced": [_ok("paper.pdf", 2.0), _ok("form.pdf", 0.4), _ok("page.html", 0.01)],
}


def _rebuild(score, tmp_path: Path) -> tuple[str, dict]:
    return score.build(
        tmp_path / "corpus",
        tmp_path / "out",
        expect=TOOLS,
        manifest=REPORT_MANIFEST,
        details_link="results/report.md",
    )


def _caveats(text: str) -> str:
    return text.split("## Caveats", 1)[1].split("\n## ", 1)[0]


def test_the_same_machine_ratio_counts_only_documents_both_converted(report, score, tmp_path):
    out = tmp_path / "out"
    for tool, files in REFERENCES.items():
        _write_reference(out, tool, files)
    text, data = _rebuild(score, tmp_path)

    docling = data["tools"]["docling"]["reference"]["against_papyrus"]
    assert docling["documents"] == 3  # not scan.pdf: the reference did not convert it
    assert docling["tool_median_s"] == 4.0 and docling["papyrus_median_s"] == 0.5
    assert docling["ratio_of_medians"] == pytest.approx(8.0)  # the headline
    assert docling["median_of_ratios"] == pytest.approx(10.0)  # 10, 8 and 20
    marker = data["tools"]["marker-fast"]["reference"]["against_papyrus"]
    assert marker["documents"] == 2  # not form.pdf: Marker timed out on it
    assert marker["ratio_of_medians"] == pytest.approx(15.5 / 1.505)
    mineru = data["tools"]["mineru"]["reference"]["against_papyrus"]
    assert mineru["documents"] == 2 and mineru["ratio_of_medians"] == pytest.approx(20.0)
    assert data["tools"]["marker-balanced"]["reference"]["against_papyrus"]["documents"] == 0

    row = _table_rows(text, SAME_MACHINE_ROW)
    assert row == ["1×", "—", "8.0×", "10×", "—", "20×"]
    section = text.split(SAME_MACHINE_SECTION, 1)[1].split("\n## ", 1)[0]
    assert "ratio of median times" in section and "headline" in section
    assert "8.0× slower" in section and "20× slower" in section
    assert "no document converted by both" in section  # Marker balanced
    # Absolute times are untouched: the median row is still over every document Docling converted.
    assert _table_rows(text, "median seconds per document")[2] == "6.50"


def test_a_tool_faster_than_papyrus_on_its_machine_reads_faster(report, score, tmp_path):
    out = tmp_path / "out"
    _write_reference(out, "docling", [_ok("paper.pdf", 25.0), _ok("form.pdf", 5.0), _ok("page.html", 0.5)])
    text, _ = _rebuild(score, tmp_path)
    assert _table_rows(text, SAME_MACHINE_ROW)[2] == "0.8×"
    section = text.split(SAME_MACHINE_SECTION, 1)[1].split("\n## ", 1)[0]
    assert "1.2× faster" in section


def test_references_for_every_timed_tool_make_the_ratios_same_machine(report, score, tmp_path):
    out = tmp_path / "out"
    # GitHub put the jobs on different CPUs; each reference ran on its own tool's machine.
    _set_cpu(out, "docling", "AMD EPYC 9V45 96-Core Processor")
    _set_cpu(out, "marker-fast", "Intel(R) Xeon(R) 6975P-C")
    before, _ = _rebuild(score, tmp_path)
    assert "Speed comparisons are across different CPUs" in _caveats(before)

    for tool, files in REFERENCES.items():
        _write_reference(out, tool, files)
    text, _ = _rebuild(score, tmp_path)
    caveats = _caveats(text)
    assert "across different CPUs" not in caveats
    assert "same machine" in caveats and "speed ratios against Papyrus" in caveats
    # The absolute times still come from different CPUs, and the report still says so.
    assert "AMD EPYC 9V45 96-Core Processor" in caveats
    assert "Runners: GitHub assigns a machine to each job" in text


def test_a_tool_without_a_reference_keeps_the_cross_cpu_disclosure(report, score, tmp_path):
    out = tmp_path / "out"
    _set_cpu(out, "docling", "AMD EPYC 9V45 96-Core Processor")
    _set_cpu(out, "mineru", "Intel(R) Xeon(R) 6975P-C")
    _write_reference(out, "docling", REFERENCES["docling"])
    _write_reference(out, "marker-fast", REFERENCES["marker-fast"])
    text, data = _rebuild(score, tmp_path)

    assert "reference" not in data["tools"]["mineru"]
    row = _table_rows(text, SAME_MACHINE_ROW)
    assert row[2] == "8.0×" and row[5] == "— (no reference)"
    caveats = _caveats(text)
    same, fallback = caveats.split("No same-machine ratio for", 1)
    fallback = fallback.split("Recall and the other scores", 1)[0]
    assert "Docling 2.156.0" in same and "Marker 2.2.1 fast" in same
    assert fallback.startswith(" MinerU 4.3.0 basic (no Papyrus reference in its results)")
    assert "Intel(R) Xeon(R) 6975P-C" in fallback and "Docling" not in fallback
    assert "includes the difference between their CPUs" in fallback


def test_a_reference_that_recorded_a_different_cpu_is_not_called_same_machine(report, score, tmp_path):
    out = tmp_path / "out"
    _write_reference(out, "docling", REFERENCES["docling"], cpu="Intel(R) Xeon(R) Platinum 8370C")
    text, _ = _rebuild(score, tmp_path)

    assert _table_rows(text, SAME_MACHINE_ROW)[2] == "8.0× (different CPUs)"
    section = text.split(SAME_MACHINE_SECTION, 1)[1].split("\n## ", 1)[0]
    assert "recorded a different CPU" in section and "Intel(R) Xeon(R) Platinum 8370C" in section
    caveats = _caveats(text)
    assert (
        "No same-machine ratio for Docling 2.156.0 (its Papyrus reference recorded a different CPU" in caveats
    )
    assert "speed ratios against Papyrus" not in caveats  # no tool has one


def test_a_reference_that_failed_to_load_is_named_and_gives_no_ratio(report, score, tmp_path):
    out = tmp_path / "out"
    folder = _write_reference(out, "docling", [_failed(n) for n in ("paper.pdf", "form.pdf", "page.html")])
    data = json.loads((folder / "results.json").read_text())
    (folder / "results.json").write_text(json.dumps({**data, "load_error": "ImportError: papyrus"}))
    text, _ = _rebuild(score, tmp_path)
    assert _table_rows(text, SAME_MACHINE_ROW)[2] == "—"
    assert "No same-machine ratio for Docling 2.156.0 (its Papyrus reference failed to load)" in text


def test_an_old_run_without_references_scores_exactly_as_before(report, score, tmp_path):
    text, data = report
    assert SAME_MACHINE_SECTION not in text and SAME_MACHINE_ROW not in text
    assert "same machine" not in text
    assert all("reference" not in info for info in data["tools"].values())
    assert "same runner type, so the ratios are fair" in text

    out = tmp_path / "out"
    # Neither of these is a reference: Papyrus is its own, and a corrupt file is no run at all.
    (out / "bench-papyrus" / "papyrus-reference" / "papyrus").mkdir(parents=True)
    (out / "bench-papyrus" / "papyrus-reference" / "papyrus" / "results.json").write_text(
        (out / "bench-papyrus" / "results.json").read_text()
    )
    (out / "bench-docling" / "papyrus-reference" / "papyrus").mkdir(parents=True)
    (out / "bench-docling" / "papyrus-reference" / "papyrus" / "results.json").write_text("{not json")
    again, data_again = _rebuild(score, tmp_path)
    assert again == text
    assert json.dumps(data_again, sort_keys=True) == json.dumps(data, sort_keys=True)


def test_the_workflow_runs_papyrus_on_each_tools_machine_after_the_tool():
    yaml = pytest.importorskip("yaml")
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "bench.yml").read_text())
    convert = workflow["jobs"]["convert"]
    steps = convert["steps"]
    names = [s.get("name", s.get("uses", "")) for s in steps]

    tool_run = next(i for i, s in enumerate(steps) if "convert_all.py" in s.get("run", ""))
    assert '"${{ matrix.tool }}" corpus out' in steps[tool_run]["run"]
    reference = [i for i, s in enumerate(steps) if "REF_VENV" in s.get("run", "")]
    assert len(reference) == 2, names  # install, then run
    assert reference, names
    upload = next(i for i, s in enumerate(steps) if "upload-artifact" in s.get("uses", ""))
    for i in reference:
        step = steps[i]
        # After the tool, so Papyrus never warms a cache for it; before the upload, which carries it.
        assert tool_run < i < upload, names
        assert step["continue-on-error"] is True, step.get("name")
        assert step.get("timeout-minutes"), step.get("name")
        assert "matrix.tool != 'papyrus'" in step["if"] and "!cancelled()" in step["if"]
    install = next(steps[i] for i in reference if "pip" in steps[i]["run"] and "install ." in steps[i]["run"])
    run = next(steps[i] for i in reference if "convert_all.py papyrus" in steps[i]["run"])
    assert "$REF_VENV" in install["run"] and "$REF_VENV" in run["run"]
    assert convert["env"]["REF_VENV"] != convert["env"]["VENV"]  # its own venv, not the tool's
    # The reference lands inside the tool's artifact, where score.py looks for it.
    assert 'corpus "out/${{ matrix.tool }}/papyrus-reference"' in run["run"]
    assert steps[upload]["with"]["path"] == "out/${{ matrix.tool }}/"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    # a zombie still answers signal 0; ps tells it apart
    state = os.popen(f"ps -o stat= -p {pid}").read().strip()
    return bool(state) and not state.startswith("Z")


def _wait_gone(pid: int, seconds: float = 5) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not _alive(pid):
            return True
        time.sleep(0.05)
    return not _alive(pid)


def test_descendants_finds_a_child_in_another_session(convert_all):
    import subprocess

    child = subprocess.Popen(["sleep", "300"], start_new_session=True)
    try:
        assert child.pid in convert_all.descendants(os.getpid())
    finally:
        child.kill()
        child.wait()


@pytest.mark.parametrize("stuck", [True, False], ids=["killed-when-stuck", "stopped-cleanly"])
def test_a_server_the_worker_started_in_its_own_session_does_not_outlive_it(
    convert_all, monkeypatch, tmp_path, fast_limits, stuck
):
    pidfile = tmp_path / "server.pid"

    def fake(path: Path) -> str:
        import subprocess

        if not pidfile.exists():
            server = subprocess.Popen(["sleep", "300"], start_new_session=True)
            pidfile.write_text(str(server.pid))
        if stuck:
            signal.signal(signal.SIGALRM, signal.SIG_IGN)  # stuck past the alarm, so the worker is killed
            time.sleep(60)
        return ""

    monkeypatch.setattr(convert_all, "load", lambda t: fake)
    (tmp_path / "out").mkdir()
    worker, error, _ = convert_all.start("papyrus", tmp_path / "out")
    assert worker is not None, error
    try:
        record, usable = convert_all.convert_in(worker, _corpus(tmp_path, {"a.pdf": 1}) / "a.pdf")
        assert (record["status"] == "timeout") == stuck
        if stuck:
            assert not usable
            worker.kill()  # what the run does before it restarts the worker
        else:
            worker.stop()
        assert _wait_gone(int(pidfile.read_text())), "the setsid'd server outlived its worker"
    finally:
        if pidfile.exists():
            with contextlib.suppress(OSError):
                os.kill(int(pidfile.read_text()), signal.SIGKILL)
