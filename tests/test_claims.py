"""The public claims ledger (scripts/claims_check.py): a claim with no evidence, or a number
that disagrees with its source, fails; the current site passes.

The synthetic trees below use made-up figures on purpose: the checker must read RESULTS.md,
never remember today's numbers.
"""

# ruff: noqa: E501  (fixture text and long assertions)
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location("claims_check", ROOT / "scripts" / "claims_check.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["claims_check"] = module
    spec.loader.exec_module(module)
    return module


cc = _load()

# A run in the older, hand-written shape: three tools, laptop.
RESULTS_OLD = """# Papyrus vs MarkItDown vs Docling

12 real public documents, scored against ground truth taken from the
source files themselves. Run 2030-01-02 on an Apple-silicon laptop (CPU only).

| | Papyrus 9.9.9 | MarkItDown 1.1.1 | Docling 2.2.2 |
|---|---:|---:|---:|
| converted (of 12) | **12** | **12** | 10 |
| text recall | 90% | **95%** | 91% |
| median seconds per document | **0.02** | 0.30 | 0.20 |
| seconds for all 4 PDFs | **20** | 50 | 100 |

## By format

| | Papyrus | MarkItDown | Docling |
|---|---:|---:|---:|
| **PDF** (4) text recall | **98%** | 91% | 85% |
| PDF heading recall | **100%** | 0% | **100%** |
| **Word** (3) text / headings / table cells | 100 / **100** / **100%** | 100 / 50 / 98% | 100 / **100** / 98% |
"""

# The generated shape: five tools, a runner, labels that say "real documents".
RESULTS_NEW = """# Papyrus vs MarkItDown, Docling, Marker and MinerU

12 real public documents (4 digital PDFs, 0 scanned PDFs, and other files), scored against
ground truth. Run 2031-05-06 on GitHub Actions `ubuntu-latest`, CPU only.

| | Papyrus 9.9.9 | MarkItDown 1.1.1 | Docling 2.2.2 | Marker 3.0 | MinerU 4.0 |
|---|---:|---:|---:|---:|---:|
| converted (of 12 real documents) | **12** | **12** | 10 | 4 of 4 accepted | 4 of 4 accepted |
| text recall | 90% | **95%** | 91% | 80% | 70% |
| median seconds per document | **0.02** | 0.30 | 0.20 | 9.00 | 8.00 |
| seconds for all 4 PDFs | **20** | 50 | 100 | 60 | 70 |

## By format

| | Papyrus | MarkItDown | Docling | Marker | MinerU |
|---|---:|---:|---:|---:|---:|
| **PDF** (4) text recall | **98%** | 91% | 85% | 70% | 60% |
| PDF heading recall | **100%** | 0% | **100%** | 90% | 80% |
"""

SCORES = {
    "tools": ["papyrus", "markitdown", "docling"],
    "documents": [
        {"name": "a.pdf", "family": "pdf", "tools": {
            "papyrus": {"ok": True, "seconds": 1.0},
            "markitdown": {"ok": True, "seconds": 2.0},
            "docling": {"ok": True, "seconds": 9.0}}},
        {"name": "b.docx", "family": "docx", "tools": {
            "papyrus": {"ok": True, "seconds": 0.1},
            "markitdown": {"ok": True, "seconds": 0.2},
            "docling": {"ok": True, "seconds": 0.9}}},
    ],
}  # fmt: skip

README = """# Papyrus

## Benchmarks

12 real public documents, scored against ground truth taken from the source files.
Run 2030-01-02 on an Apple-silicon laptop (CPU only).

| | Papyrus 9.9.9 | MarkItDown 1.1.1 | Docling 2.2.2 |
|---|---:|---:|---:|
| converted (of 12) | **12** | **12** | 10 |
| median seconds per document | **0.02** | 0.30 | 0.20 |
| seconds for all 4 PDFs | **20** | 50 | 100 |

Papyrus is the fastest on every format.

## Limits

Papyrus Cloud caps uploads at 4 MB.
"""

CLAIMS_TS = """
export function buildClaims(docsUrl: string | undefined): Claim[] {
  return [
    {
      id: "speed",
      text: "5× faster than Docling on PDFs",
      href: "/benchmark#results",
      figure: "5×",
      detail: "faster than Docling on PDFs. The benchmark's 4 PDFs took 20 s on a laptop CPU; Docling took 100 s.",
    },
    {
      id: "pdf-text",
      text: "Keeps more of a PDF's words than MarkItDown or Docling",
      href: "/benchmark#results",
      figure: "98%",
      detail: "of the words in those PDFs kept. MarkItDown kept 91%, Docling 85%.",
    },
    { id: "formats", text: "What each format keeps, and where it stops", href: "/formats" },
  ];
}
"""

LIMITS_TS = """
export const HOSTED_FILE_BYTES = 4 * 1024 * 1024;
export const HOSTED_FILE_LABEL = "4 MB";
export const HOSTED_PDF_PAGES = 40;
"""


def make_tree(
    tmp: Path, *, results: str = RESULTS_OLD, readme: str = README, claims_ts: str = CLAIMS_TS
) -> Path:
    files = {
        "bench/RESULTS.md": results,
        "web/content/RESULTS.md": results,
        "bench/results/scores.json": json.dumps(SCORES),
        "README.md": readme,
        "web/lib/claims.ts": claims_ts,
        "web/lib/limits.ts": LIMITS_TS,
        "web/lib/privacy.ts": 'export const PRIVACY_SECTIONS = [{ id: "short" }];',
        "web/app/benchmark/page.tsx": '<Frame id="results" />',
        "web/app/formats/page.tsx": "export default function Page() {}",
        "src/papyrus/formats.json": json.dumps(
            {"families": [{"family": "PDF (digital)", "limits": "Locally: 2,000 pages."}]}
        ),
        "docs/cloud.md": "# Papyrus Cloud\n\n## Limits\n\nThe hosted demo caps uploads at 4 MB and converts 40 pages of a PDF.\n",
    }
    for rel, text in files.items():
        path = tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp


def written(tmp: Path) -> Path:
    """A tree whose ledger is current: the baseline each failing case then breaks."""
    assert cc.main(["--root", str(tmp), "--write"]) == 0
    assert cc.main(["--root", str(tmp)]) == 0
    return tmp


def problems(tmp: Path, capsys) -> str:
    capsys.readouterr()
    cc.main(["--root", str(tmp)])
    return capsys.readouterr().err


def edit(tmp: Path, rel: str, old: str, new: str) -> None:
    path = tmp / rel
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{rel} has no {old!r}"
    path.write_text(text.replace(old, new), encoding="utf-8")


# --- the synthetic tree is a valid baseline --------------------------------


def test_a_consistent_tree_passes_whatever_the_figures_are(tmp_path):
    written(make_tree(tmp_path))


def test_the_ledger_lists_each_claim_with_where_evidence_and_checked(tmp_path):
    tree = written(make_tree(tmp_path))
    page = (tree / "docs" / "claims.md").read_text()
    assert "| Claim | Where | Evidence | Checked |" in page
    assert re.search(
        r"\| 5× faster than Docling on PDFs \| web/lib/claims\.ts, `speed` \|.*RESULTS\.md.*\| yes \|", page
    )
    assert "```" not in page  # no fences: nothing for the docs command check to run


# --- a claim with no evidence fails ----------------------------------------


def test_a_figure_no_source_states_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(
        tree,
        "README.md",
        "Papyrus Cloud caps uploads at 4 MB.",
        "Papyrus Cloud caps uploads at 4 MB and converts in 3 seconds.",
    )
    err = problems(tree, capsys)
    assert "3 seconds" in err and "no source" in err


def test_a_comparative_no_rule_checks_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "README.md", "Papyrus Cloud caps", "Papyrus is the best converter. Papyrus Cloud caps")
    assert "best" in problems(tree, capsys)


def test_a_homepage_claim_linking_to_a_missing_page_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "web/lib/claims.ts", 'href: "/formats"', 'href: "/nowhere"')
    assert "/nowhere" in problems(tree, capsys)


def test_a_homepage_claim_linking_to_a_missing_anchor_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "web/lib/claims.ts", 'href: "/formats"', 'href: "/benchmark#missing"')
    assert "#missing" in problems(tree, capsys)


# --- a number that disagrees with its source fails -------------------------


def test_a_limit_that_disagrees_with_the_constant_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "README.md", "caps uploads at 4 MB", "caps uploads at 5 MB")
    err = problems(tree, capsys)
    assert "5 MB" in err and "disagrees" in err


def test_a_readme_table_cell_that_disagrees_with_results_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(
        tree,
        "README.md",
        "| seconds for all 4 PDFs | **20** | 50 | 100 |",
        "| seconds for all 4 PDFs | **20** | 50 | 90 |",
    )
    err = problems(tree, capsys)
    assert "README says 90" in err and "RESULTS.md says 100" in err


def test_a_homepage_figure_that_disagrees_with_results_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "web/lib/claims.ts", 'figure: "5×"', 'figure: "6×"')
    assert "5×" in problems(tree, capsys)


def test_a_homepage_recall_that_disagrees_with_results_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "web/lib/claims.ts", "Docling 85%", "Docling 86%")
    assert "Docling should read 85%" in problems(tree, capsys)


def test_a_times_faster_claim_is_computed_from_results(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(
        tree,
        "README.md",
        "Papyrus is the fastest",
        "Papyrus is 5× faster than Docling on PDFs, and the fastest",
    )
    cc.main(["--root", str(tree), "--write"])
    assert cc.main(["--root", str(tree)]) == 0
    edit(tree, "README.md", "5× faster than Docling", "9× faster than Docling")
    assert "says 5×" in problems(tree, capsys)


def test_a_run_line_must_match_results(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "README.md", "Run 2030-01-02", "Run 2029-12-31")
    assert "bench/RESULTS.md says 2030-01-02" in problems(tree, capsys)


def test_fastest_on_every_format_needs_the_per_format_timings(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    scores = json.loads((tree / "bench/results/scores.json").read_text())
    scores["documents"][1]["tools"]["markitdown"]["seconds"] = 0.05  # faster than Papyrus on Word
    (tree / "bench/results/scores.json").write_text(json.dumps(scores))
    err = problems(tree, capsys)
    assert "not the fastest" in err and "docx" in err


# --- RESULTS.md in its old and its new shape --------------------------------


@pytest.mark.parametrize("results", [RESULTS_OLD, RESULTS_NEW], ids=["old", "new"])
def test_both_results_shapes_parse(results):
    res = cc.parse_results(results)
    assert res.pdfs() == 4 and res.documents() == 12
    secs = cc.pdf_seconds(res)
    assert secs["Papyrus"] == 20 and secs["Docling"] == 100
    assert res.find_row(r"pdf \(\d+\) text recall")["Papyrus"] == "98%"
    assert res.find_row(r"pdf heading recall")["Docling"] == "100%"
    assert cc.rule_times_faster(res, "Docling", 5)[0]
    assert not cc.rule_times_faster(res, "Docling", 17)[0]
    assert cc.norm_label("converted (of 12 real documents)") == cc.norm_label("converted (of 12)")


def test_the_new_shape_flags_every_claim_it_changes(tmp_path, capsys):
    """After a refresh adds Marker and MinerU and moves to a runner, the old copy fails loudly."""
    tree = written(make_tree(tmp_path))
    for rel in ("bench/RESULTS.md", "web/content/RESULTS.md"):
        (tree / rel).write_text(RESULTS_NEW)
    err = problems(tree, capsys)
    assert "laptop" in err  # the README and homepage still say laptop; the new run says GitHub Actions
    assert "2031-05-06" in err or "2030-01-02" in err


def test_a_tool_that_beats_papyrus_on_pdf_text_breaks_the_leads_claim(tmp_path):
    res = cc.parse_results(
        RESULTS_NEW.replace(
            "| **PDF** (4) text recall | **98%** | 91% | 85% | 70% | 60% |",
            "| **PDF** (4) text recall | 98% | 91% | 85% | **99%** | 60% |",
        )
    )
    ok, why = cc.rule_pdf_text_leads(res)
    assert not ok and "Marker" in why


# --- the ledger page itself -------------------------------------------------


def test_a_stale_ledger_fails_and_write_fixes_it(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "docs/claims.md", "| yes |", "| no |")
    assert "out of date" in problems(tree, capsys)
    assert cc.main(["--root", str(tree), "--write"]) == 0
    assert cc.main(["--root", str(tree)]) == 0


def test_write_still_fails_on_a_claim_without_evidence(tmp_path):
    tree = make_tree(tmp_path)
    edit(tree, "README.md", "caps uploads at 4 MB", "caps uploads at 5 MB")
    assert cc.main(["--root", str(tree), "--write"]) == 1
    assert "| no |" in (tree / "docs" / "claims.md").read_text()


def test_the_checker_is_standard_library_only():
    source = (ROOT / "scripts" / "claims_check.py").read_text()
    imports = set(re.findall(r"^(?:from|import) (\w+)", source, re.M))
    assert imports <= {
        "argparse",
        "json",
        "math",
        "re",
        "statistics",
        "sys",
        "dataclasses",
        "pathlib",
        "collections",
        "__future__",
    }


# --- the real site -----------------------------------------------------------


def test_the_current_site_passes_and_its_ledger_is_current(capsys):
    assert cc.main([]) == 0, capsys.readouterr().err


def test_every_claim_in_the_published_ledger_is_checked():
    page = (ROOT / "docs" / "claims.md").read_text()
    rows = [ln for ln in page.splitlines() if ln.startswith("| ") and not ln.startswith(("| Claim", "| ---"))]
    assert len(rows) > 50
    assert all(ln.rstrip().endswith("| yes |") for ln in rows), [
        ln[:80] for ln in rows if not ln.rstrip().endswith("| yes |")
    ]


def test_the_readme_speed_line_matches_results():
    res = cc.parse_results((ROOT / "bench" / "RESULTS.md").read_text())
    readme = (ROOT / "README.md").read_text()
    row = next(ln for ln in readme.splitlines() if re.match(r"\| seconds for all \d+ PDFs \|", ln))
    mine = [c.strip().replace("**", "") for c in row.strip().strip("|").split("|")]
    cells = res.find_row(r"seconds for all \d+ pdfs")
    # README columns are a subset of RESULTS's, by tool name: each cell equals RESULTS's.
    header = next(ln for ln in readme.splitlines() if re.match(r"\|\s*\|\s*Papyrus", ln))
    names = [c.strip().replace("**", "") for c in header.strip().strip("|").split("|")][1:]
    assert len(names) == len(mine) - 1
    for name, cell in zip(names, mine[1:], strict=False):
        assert cells[name.split()[0]] == cell, name


def test_the_ledger_is_in_the_docs_nav():
    meta = json.loads((ROOT / "docs-site" / "content" / "meta.json").read_text())
    pages = meta["pages"]
    assert "claims" in pages and pages.index("claims") > pages.index("---Reference---")
    assert (ROOT / "docs" / "claims.md").is_file()


def test_ci_runs_the_claims_check_in_the_examples_job():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    examples = ci[ci.index("\n  examples:") :]
    assert "python scripts/claims_check.py" in examples
