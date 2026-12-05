"""The repository files an open-source project is judged by."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("name", ["SECURITY.md", "CONTRIBUTING.md", "CHANGELOG.md", "CODE_OF_CONDUCT.md"])
def test_repo_file_exists_and_is_not_a_stub(name):
    text = (ROOT / name).read_text()
    assert len(text) > 400 and "TODO" not in text


def test_security_points_to_private_reporting():
    assert "security/advisories/new" in (ROOT / "SECURITY.md").read_text()


def test_bug_template_asks_for_format_version_and_sample():
    form = yaml.safe_load((ROOT / ".github/ISSUE_TEMPLATE/bug_report.yml").read_text())
    ids = {field.get("id") for field in form["body"]}
    assert {"format", "version", "interface", "sample"} <= ids


def test_parser_request_template_asks_for_format_samples_and_why():
    form = yaml.safe_load((ROOT / ".github/ISSUE_TEMPLATE/parser_request.yml").read_text())
    ids = {field.get("id") for field in form["body"]}
    assert {"format", "samples", "why"} <= ids


def test_issue_config_and_pr_template_exist():
    config = yaml.safe_load((ROOT / ".github/ISSUE_TEMPLATE/config.yml").read_text())
    assert config["blank_issues_enabled"] is False
    assert "security/advisories/new" in str(config["contact_links"])
    assert (ROOT / ".github/pull_request_template.md").read_text().strip()


def test_changelog_calls_out_the_error_body_change():
    text = (ROOT / "CHANGELOG.md").read_text()
    assert "## [Unreleased]" in text
    assert "`detail`" in text and "`bad_request`" in text and "422" in text


@pytest.mark.parametrize("name", ["SECURITY.md", "CONTRIBUTING.md"])
def test_papyrus_commands_in_docs_exist(name):
    import re

    from typer.main import get_command

    from papyrus.cli import app

    command = get_command(app)
    commands = set(command.commands)
    options = {opt for p in command.params for opt in p.opts}
    text = (ROOT / name).read_text()
    for word in re.findall(r"`?\bpapyrus ([\w-]+)", text):
        assert word in commands or word in options, f"{name}: `papyrus {word}` is not a CLI command"
    for flag in re.findall(r"`papyrus (--[\w-]+)`", text):
        assert flag in options
