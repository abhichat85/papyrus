"""Command-line behaviour, including the things that quietly lose data."""

from __future__ import annotations

import json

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
