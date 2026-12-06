"""Command-line behaviour, including the things that quietly lose data."""

from __future__ import annotations

import json
import re

from typer.testing import CliRunner

from papyrus.cli import app

runner = CliRunner()


def test_formats_lists_the_1_0_matrix_on_stdout():
    result = runner.invoke(app, ["formats"])
    assert result.exit_code == 0
    out = result.stdout
    for text in ("PDF (digital)", "Word (DOCX)", ".docx", "Audio and video", "Not in 1.0", "Supported"):
        assert text in out, text
    # The internal registry's catch-alls are not formats a user can rely on.
    for internal in ("binary", "unknown", "ole2", "(unsupported)"):
        assert internal not in out, internal
    assert result.stderr == ""


def test_version():
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "papyrus" in result.output


def test_version_flag_matches_the_version_command():
    from papyrus import __version__

    flag = runner.invoke(app, ["--version"])
    assert flag.exit_code == 0
    assert flag.output.strip() == f"papyrus {__version__}"
    assert runner.invoke(app, ["version"]).output == flag.output


def test_convert_writes_markdown_to_stdout(fixtures):
    result = runner.invoke(app, ["convert", str(fixtures / "sample.csv")])
    assert result.exit_code == 0
    assert "| Month | Revenue | Growth |" in result.output


def test_convert_writes_a_bundle(tmp_path, fixtures):
    result = runner.invoke(
        app, ["convert", str(fixtures / "sample.pptx"), "-o", str(tmp_path), "--chunk", "--ir"]
    )
    assert result.exit_code == 0
    assert (tmp_path / "sample.md").exists()
    assert (tmp_path / "sample.chunks.jsonl").exists()
    ir = json.loads((tmp_path / "sample.json").read_text())
    assert ir["blocks"]


def test_batch_conversion_never_overwrites_between_files(tmp_path, fixtures):
    """Sixteen files all named `sample.*` must produce sixteen outputs."""
    result = runner.invoke(app, ["convert", str(fixtures), "-o", str(tmp_path), "-q"])
    assert result.exit_code == 0
    written = sorted(p.name for p in tmp_path.glob("*.md"))
    assert len(written) == len(list(fixtures.glob("sample.*")))
    assert len(set(written)) == len(written)


def test_directory_needs_out_when_it_holds_many_files(fixtures):
    result = runner.invoke(app, ["convert", str(fixtures)])
    assert result.exit_code == 2
    assert "stdout can only carry one document" in result.output


def test_no_frontmatter_flag(fixtures):
    result = runner.invoke(app, ["convert", str(fixtures / "sample.md"), "--no-frontmatter"])
    assert result.exit_code == 0
    assert not result.output.startswith("---")


def test_inspect_prints_its_report_on_stdout(fixtures):
    result = runner.invoke(app, ["inspect", str(fixtures / "sample.docx")])
    assert result.exit_code == 0
    assert "docx" in result.stdout and "markdown preview" in result.stdout
    assert result.stderr == ""


def test_inspect_reports_detection_and_structure(fixtures):
    result = runner.invoke(app, ["inspect", str(fixtures / "sample.docx")])
    assert result.exit_code == 0
    assert "docx" in result.output
    assert "magic" in result.output


def test_inspect_on_a_missing_file_exits_nonzero(tmp_path):
    result = runner.invoke(app, ["inspect", str(tmp_path / "nope.pdf")])
    assert result.exit_code == 1


def test_a_failing_file_does_not_abort_the_batch(tmp_path, fixtures):
    broken = tmp_path / "broken.docx"
    broken.write_bytes((fixtures / "sample.docx").read_bytes()[:300])
    good = tmp_path / "good.md"
    good.write_text("# Fine\n\nBody.\n")
    out = tmp_path / "out"

    result = runner.invoke(app, ["convert", str(broken), str(good), "-o", str(out)])
    assert result.exit_code == 0
    assert (out / "good.md").exists()
    assert "✗" in result.output


def test_bad_option_values_are_rejected(fixtures):
    result = runner.invoke(app, ["convert", str(fixtures / "sample.md"), "--images", "sideways"])
    assert result.exit_code != 0


def test_the_file_ceiling_comes_from_the_environment_unless_max_mb_is_given(tmp_path, monkeypatch):
    big = tmp_path / "big.txt"
    big.write_text("x" * 2048)
    monkeypatch.setenv("PAPYRUS_MAX_FILE_BYTES", "1024")
    refused = runner.invoke(app, ["convert", str(big)])
    assert refused.exit_code != 0 and "PAPYRUS_MAX_FILE_BYTES" in refused.output + str(refused.exception)
    allowed = runner.invoke(app, ["convert", str(big), "--max-mb", "1"])
    assert allowed.exit_code == 0, allowed.output


def test_max_seconds_sets_the_time_budget_for_one_run(tmp_path, monkeypatch):
    """`--max-seconds` overrides PAPYRUS_MAX_SECONDS, as `--max-mb` does the file size."""
    from papyrus import cli

    seen: list[int] = []
    original = cli.Converter.convert

    def spy(self, path, options=None):
        seen.append((options or self.options).limits.max_seconds)
        return original(self, path, options)

    monkeypatch.setattr(cli.Converter, "convert", spy)
    monkeypatch.setenv("PAPYRUS_MAX_SECONDS", "7")
    doc = tmp_path / "a.txt"
    doc.write_text("hello")
    assert runner.invoke(app, ["convert", str(doc)]).exit_code == 0
    assert runner.invoke(app, ["convert", str(doc), "--max-seconds", "30"]).exit_code == 0
    assert seen == [7, 30]
    assert runner.invoke(app, ["convert", str(doc), "--max-seconds", "-1"]).exit_code != 0


def test_audio_is_refused_with_the_unsupported_message(tmp_path):
    song = tmp_path / "song.mp3"
    song.write_bytes(b"ID3\x04\x00\x00\x00\x00\x00\x00" + bytes(512))
    result = runner.invoke(app, ["convert", str(song)])
    assert result.exit_code == 1
    assert "Audio and video are not supported" in " ".join(result.output.split())
    assert "ID3" not in result.output


# ── names and hints are printed as written, never as Rich markup ─────


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_bracketed_file_names_survive_the_progress_line(tmp_path):
    doc = tmp_path / "report[draft].txt"
    doc.write_text("Hello.")
    result = runner.invoke(app, ["convert", str(doc), "-o", str(tmp_path / "out")])
    assert result.exit_code == 0
    assert "report[draft].txt" in _flat(result.stderr)


def test_bracketed_file_names_survive_an_error(tmp_path):
    doc = tmp_path / "song[live].mp3"
    doc.write_bytes(b"ID3\x04\x00\x00\x00\x00\x00\x00" + bytes(64))
    result = runner.invoke(app, ["convert", str(doc)])
    assert result.exit_code == 1
    assert "song[live].mp3" in _flat(result.stderr)


def test_bracketed_names_survive_inspect_and_not_found(tmp_path):
    doc = tmp_path / "notes[v2].txt"
    doc.write_text("Hello.")
    wide = {"COLUMNS": "400"}
    assert "notes[v2].txt" in _flat(runner.invoke(app, ["inspect", str(doc)], env=wide).stdout)
    missing = runner.invoke(app, ["inspect", str(tmp_path / "gone[1].txt")])
    assert missing.exit_code == 1 and "gone[1].txt" in _flat(missing.stderr)
    skipped = runner.invoke(app, ["convert", str(tmp_path / "gone[2].txt")])
    assert "gone[2].txt" in _flat(skipped.stderr)


def test_serve_without_the_api_extra_names_the_extra(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "uvicorn", None)  # import uvicorn -> ImportError
    result = runner.invoke(app, ["serve"])
    assert result.exit_code == 1
    assert "'papyrus-engine[api]'" in result.stderr


# ── --chunk and --ir write files, so they need -o ────────────────────


def test_chunk_and_ir_without_out_are_a_usage_error(fixtures):
    for flag in ("--chunk", "--ir"):
        result = runner.invoke(app, ["convert", str(fixtures / "sample.md"), flag])
        assert result.exit_code == 2, flag
        assert "-o" in result.stderr and flag in result.stderr
        assert result.stdout == ""


# ── -o report.md writes that file ────────────────────────────────────


def test_out_ending_in_md_writes_that_file(tmp_path, fixtures):
    target = tmp_path / "notes" / "report.md"
    result = runner.invoke(app, ["convert", str(fixtures / "sample.docx"), "-o", str(target), "--chunk"])
    assert result.exit_code == 0, result.output
    assert target.is_file() and "Quarterly" in target.read_text()
    assert (tmp_path / "notes" / "report.chunks.jsonl").is_file()


def test_out_ending_in_md_takes_one_file_only(tmp_path, fixtures):
    target = tmp_path / "all.md"
    result = runner.invoke(
        app, ["convert", str(fixtures / "sample.md"), str(fixtures / "sample.txt"), "-o", str(target)]
    )
    assert result.exit_code == 2
    assert "directory" in _flat(result.stderr)
    assert not target.exists()


# ── help reads as help ───────────────────────────────────────────────


def test_help_shows_no_internal_type_names():
    for command in ("convert", "inspect", "serve"):
        text = runner.invoke(app, [command, "--help"], env={"COLUMNS": "200"}).stdout
        # Typer forces colour under GITHUB_ACTIONS, splitting "--show" with ANSI codes.
        text = re.sub(r"\x1b\[[0-9;]*m", "", text)
        usage = next(line for line in text.splitlines() if "Usage:" in line)
        assert "{paths}" not in usage and "{path}" not in usage, command
        # Typer's own --help row says <bool> from 0.28 on, which pyproject excludes.
        # Match option names wherever the layout puts them ("│ --show", "--show", "-s, --show").
        options = [
            line
            for line in text.splitlines()
            if "--" in line and "--help" not in line and "Usage:" not in line
        ]
        assert options, command
        for line in options:
            assert "<bool>" not in line and "<str>" not in line and "<int>" not in line, (command, line)


def test_typer_is_pinned_below_the_release_that_prints_bool_in_help():
    from pathlib import Path

    pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text()
    assert '"typer>=0.15.0,<0.28"' in pyproject


def test_every_serve_option_has_help():
    from typer.main import get_command

    serve = get_command(app).commands["serve"]
    for param in serve.params:
        if param.name != "help":
            assert getattr(param, "help", None), param.name


def test_serve_logs_each_request_once(monkeypatch):
    """The API writes one line per request itself; uvicorn's access log would repeat it."""
    import types

    calls: list[dict] = []
    fake = types.SimpleNamespace(run=lambda app_path, **kwargs: calls.append({"app": app_path, **kwargs}))
    monkeypatch.setitem(__import__("sys").modules, "uvicorn", fake)
    result = runner.invoke(app, ["serve", "--port", "9999"])
    assert result.exit_code == 0, result.output
    assert calls == [
        {
            "app": "papyrus.api.main:app",
            "host": "127.0.0.1",
            "port": 9999,
            "reload": False,
            "access_log": False,
        }
    ]


def test_the_container_logs_each_request_once():
    from pathlib import Path

    dockerfile = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text()
    cmd = next(line for line in dockerfile.splitlines() if line.startswith("CMD exec uvicorn"))
    assert "--no-access-log" in cmd


def test_python_dash_m_papyrus_runs_the_cli():
    import os
    import subprocess
    import sys
    from pathlib import Path

    from papyrus import __version__

    src = str(Path(__file__).resolve().parents[1] / "src")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([src, os.environ.get("PYTHONPATH", "")])}
    proc = subprocess.run(
        [sys.executable, "-m", "papyrus", "--version"], capture_output=True, text=True, env=env, timeout=60
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == f"papyrus {__version__}"
