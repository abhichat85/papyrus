"""The privacy-evidence citation checker, and the real file it guards."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_privacy_evidence.py"

spec = importlib.util.spec_from_file_location("check_privacy_evidence", SCRIPT)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def _tree(tmp_path: Path, doc: str) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("one\ntwo\ndef thing():\n    pass\nfive\n", encoding="utf-8")
    evidence = tmp_path / "evidence.md"
    evidence.write_text(doc, encoding="utf-8")
    return evidence


def test_current_evidence_file_passes():
    assert checker.check() == []
    result = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_good_cites_pass(tmp_path):
    doc = "| s | `src/a.py:3` (`thing`), `:1-2`, `src/a.py:4,5` |\n"
    assert checker.check(_tree(tmp_path, doc), tmp_path) == []


def test_line_past_end_of_file_fails(tmp_path):
    problems = checker.check(_tree(tmp_path, "| s | `src/a.py:4-9` |\n"), tmp_path)
    assert len(problems) == 1
    assert "src/a.py:4-9" in problems[0] and "outside the file" in problems[0]


def test_missing_file_fails(tmp_path):
    problems = checker.check(_tree(tmp_path, "| s | `src/gone.py:1` |\n"), tmp_path)
    assert len(problems) == 1 and "no such file" in problems[0]


def test_identifier_not_in_cited_lines_fails(tmp_path):
    problems = checker.check(_tree(tmp_path, "| s | `src/a.py:1-2` (`thing`) |\n"), tmp_path)
    assert len(problems) == 1 and "`thing` is not in the cited lines" in problems[0]


def test_bare_line_continues_the_row_path(tmp_path):
    problems = checker.check(_tree(tmp_path, "| s | `src/a.py:1`, `:2`, `:99` |\n"), tmp_path)
    assert len(problems) == 1 and "src/a.py::99".replace("::", ":") in problems[0]


def test_every_bad_cite_is_listed_and_exit_is_nonzero(tmp_path):
    evidence = _tree(tmp_path, "| s | `src/a.py:50` and `src/b.py:1` |\n")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(evidence), "--root", str(tmp_path)], capture_output=True, text=True
    )
    assert result.returncode == 1
    assert "src/a.py:50" in result.stderr and "src/b.py:1" in result.stderr


def test_ci_runs_the_checker_in_the_engine_job():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    engine = ci.split("\n  hosted:")[0]
    assert "scripts/check_privacy_evidence.py" in engine
