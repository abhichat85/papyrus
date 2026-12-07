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

The Papyrus Cloud demo answers inside its 60-second window.

Papyrus Cloud converts the first 40 pages of a PDF.

Papyrus Cloud takes a Word file up to 4 MB.

Run it locally and the ceiling is 50 MB.
"""

CLAIMS_TS = """
export function buildClaims(docsUrl: string | undefined): Claim[] {
  return [
    {
      id: "speed",
      text: "The fastest median time per document of every tool in the benchmark",
      href: "/benchmark#results",
      figure: "0.02 s",
      detail: "Papyrus's median is 0.02 s per document on a laptop CPU, the lowest of the tools. MarkItDown 0.30 s, Docling 0.20 s.",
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


FORMAT_PAGES_TS = """
export const FORMAT_PAGES: FormatPage[] = [
  {
    slug: "pdf",
    name: "PDF",
    family: "PDF (digital)",
    title: "PDF to Markdown",
    description: "Convert a PDF to Markdown with its headings and tables.",
    extensions: [".pdf"],
    mode: "file",
  },
];
"""

PLANS = {
    "free": {
        "name": "free",
        "pages_per_month": 1000,
        "max_file_bytes": 10485760,
        "max_pages_per_document": 50,
        "requests_per_minute": 10,
        "max_keys": 5,
    }
}

CONFIG_PY = """
    max_file_bytes: int = field(default_factory=lambda: _int_env("PAPYRUS_MAX_FILE_BYTES", 50 * 1024 * 1024))
"""

DEV_LIMITS_MD = """# Papyrus Dev limits

| Limit | Free |
| --- | --- |
| Pages a month | 1,000 pages |

Each file can be 10 MB per file, and 50 pages per document, with 10 requests a minute and up to 5 active keys.
"""


@pytest.fixture(autouse=True)
def small_required_ids(request, monkeypatch):
    """Synthetic trees carry two of the real homepage claims; the real tree keeps the real list."""
    if "tmp_path" in request.fixturenames:
        monkeypatch.setattr(cc, "REQUIRED_HOMEPAGE_IDS", ("speed", "pdf-text"))
        monkeypatch.setattr(
            cc, "REQUIRED_GROUPS", ("Homepage", "README", "Format pages", "/pricing", "/cloud", "Docs")
        )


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
        "web/app/sponsor/page.tsx": "",  # empty: the new surfaces yield nothing in a synthetic tree
        "web/app/security/page.tsx": "",
        "docs/privacy-evidence.md": "# Privacy evidence\n",
        "web/app/benchmark/page.tsx": '<Frame id="results" />',
        "web/app/formats/page.tsx": "export default function Page() {}",
        "src/papyrus/formats.json": json.dumps(
            {
                "families": [
                    {
                        "family": "PDF (digital)",
                        "limits": "Hosted: 40 pages on the site. Locally: 2,000 pages (PAPYRUS_MAX_PDF_PAGES).",
                    },
                    {"family": "Word (DOCX)", "limits": "50 MB per file."},
                ]
            }
        ),
        "web/lib/format-pages.ts": FORMAT_PAGES_TS,
        "web/lib/plans.ts": "export const FREE = 1;\n",
        "web/content/plans.json": json.dumps(PLANS),
        "web/app/pricing/page.tsx": "export default function Page() {}\n",
        "web/app/cloud/page.tsx": "export default function Page() {}\n",
        "web/app/api/convert/route.ts": "export const maxDuration = 60;\n",
        "src/papyrus/config.py": CONFIG_PY,
        "docs/dev/limits.md": DEV_LIMITS_MD,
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
        r"\| The fastest median time per document of every tool in the benchmark \| web/lib/claims\.ts, `speed` \|.*RESULTS\.md.*\| yes \|",
        page,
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
    assert "'3 seconds'" in err and "disagrees" in err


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
    edit(tree, "web/lib/claims.ts", 'figure: "0.02 s"', 'figure: "0.5 s"')
    assert "figure 0.5 s but RESULTS.md gives 0.02 s" in problems(tree, capsys)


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


# --- the per-format timings file: results.json (the refresh) or scores.json (before) ---


def score_py_results(tools: dict[str, dict[str, float | None]]) -> dict:
    """The shape bench/score.py writes: ``tools`` is {id: info}, each document has per-tool entries."""

    def entry(seconds):
        if seconds is None:
            return {"status": "n/a", "ok": False, "seconds": None, "error": None}
        return {"status": "ok", "ok": True, "seconds": seconds, "error": None}

    documents = []
    for family, name in (("pdf", "a.pdf"), ("docx", "b.docx")):
        documents.append(
            {
                "name": name,
                "family": family,
                "fuzz": False,
                "pages": None,
                "tools": {t: entry(times.get(family)) for t, times in tools.items()},
            }
        )
    return {
        "generated": "2031-05-06",
        "tools": {t: {"label": cc.TOOL_NAMES[t], "status": "ok"} for t in tools},
        "documents": documents,
        "missing": [],
    }


FAST = {
    "papyrus": {"pdf": 1.0, "docx": 0.1},
    "markitdown": {"pdf": 2.0, "docx": 0.2},
    "docling": {"pdf": 9.0, "docx": 0.9},
    "marker-fast": {"pdf": 5.0},
    "mineru": {"pdf": 6.0},
}


def refreshed_tree(tmp_path, tools=FAST):
    tree = make_tree(tmp_path, results=RESULTS_NEW, readme=README_NEW, claims_ts=CLAIMS_TS_NEW)
    (tree / "bench/results/scores.json").unlink()
    (tree / "bench/results/results.json").write_text(json.dumps(score_py_results(tools)))
    return tree


README_NEW = README.replace(
    "Run 2030-01-02 on an Apple-silicon laptop (CPU only).",
    "Run 2031-05-06 on GitHub Actions ubuntu-latest, CPU only.",
)
CLAIMS_TS_NEW = CLAIMS_TS.replace("on a laptop CPU", "on a CPU")


def test_the_score_py_results_json_shape_works_and_marker_variants_map_to_marker(tmp_path):
    written(refreshed_tree(tmp_path))
    ok, why = cc.fastest_every_format(
        cc.parse_results(RESULTS_NEW), score_py_results(FAST), "bench/results/results.json"
    )
    assert ok and "results.json" in why
    assert "Marker converted no docx document" in why and "MinerU converted no docx document" in why


def test_balanced_marker_counts_as_the_marker_column(tmp_path):
    tools = {k: v for k, v in FAST.items() if k != "marker-fast"} | {"marker-balanced": {"pdf": 7.0}}
    written(refreshed_tree(tmp_path, tools))


def test_results_json_is_read_before_a_stale_scores_json(tmp_path):
    tree = refreshed_tree(tmp_path)
    stale = {
        "tools": ["papyrus"],
        "documents": [{"family": "pdf", "tools": {"papyrus": {"ok": True, "seconds": 99.0}}}],
    }
    (tree / "bench/results/scores.json").write_text(json.dumps(stale))
    written(tree)


def test_a_stale_tools_file_next_to_results_with_extra_tools_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    for rel in ("bench/RESULTS.md", "web/content/RESULTS.md"):
        (tree / rel).write_text(RESULTS_NEW)
    (tree / "README.md").write_text(README_NEW)
    (tree / "web/lib/claims.ts").write_text(CLAIMS_TS_NEW)
    err = problems(tree, capsys)  # scores.json still lists three tools
    assert "no timings for Marker, MinerU" in err and "stale or partial" in err


def test_a_partial_results_json_fails_naming_the_missing_tool(tmp_path, capsys):
    tools = {k: v for k, v in FAST.items() if k != "mineru"}
    tree = refreshed_tree(tmp_path, tools)
    err = problems(tree, capsys)
    assert "no timings for MinerU" in err


def test_a_missing_timings_file_fails_with_the_expected_paths(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    (tree / "bench/results/scores.json").unlink()
    err = problems(tree, capsys)
    assert "bench/results/results.json" in err and "renamed scores.json to results.json" in err


def test_a_tool_that_beats_papyrus_in_a_family_fails_but_one_with_no_results_there_is_named():
    res = cc.parse_results(RESULTS_NEW)
    faster = {**FAST, "marker-fast": {"pdf": 0.5}}
    ok, why = cc.fastest_every_format(res, score_py_results(faster), "bench/results/results.json")
    assert not ok and "pdf: Marker 0.5 s < Papyrus 1 s" in why


def test_medians_compare_only_documents_both_tools_converted():
    res = cc.parse_results(RESULTS_OLD)
    data = {
        "tools": ["papyrus", "markitdown", "docling"],
        "documents": [
            {
                "family": "pdf",
                "tools": {
                    "papyrus": {"ok": True, "seconds": 5.0},
                    "markitdown": {"ok": True, "seconds": 1.0},
                    "docling": {"ok": True, "seconds": 9.0},
                },
            },
            {
                "family": "pdf",
                "tools": {
                    "papyrus": {"ok": True, "seconds": 0.1},
                    "markitdown": {"ok": False, "seconds": None},
                    "docling": {"ok": True, "seconds": 9.0},
                },
            },
        ],
    }
    ok, why = cc.fastest_every_format(res, data)
    assert (
        not ok and "over 1 shared documents" in why
    )  # MarkItDown only shared the slow one, and beat Papyrus there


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
        "importlib",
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
    # README columns are a subset of RESULTS's, by tool name: each cell equals RESULTS's.
    header = next(ln for ln in readme.splitlines() if re.match(r"\|\s*\|\s*Papyrus", ln))
    names = [c.strip().replace("**", "") for c in header.strip().strip("|").split("|")][1:]
    assert len(names) == len(mine) - 1
    for name, cell in zip(names, mine[1:], strict=False):
        assert res.rows["seconds for all 7 pdfs"][res.tools.index(name)] == cell, name


def test_the_ledger_is_in_the_docs_nav():
    meta = json.loads((ROOT / "docs-site" / "content" / "meta.json").read_text())
    pages = meta["pages"]
    assert "claims" in pages and pages.index("claims") > pages.index("---How it works---")
    assert (ROOT / "docs" / "claims.md").is_file()


def test_ci_runs_the_claims_check_in_the_examples_job():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    examples = ci[ci.index("\n  examples:") :]
    assert "python scripts/claims_check.py" in examples


# --- figures match only their own product's constants -----------------------


def test_a_hosted_cap_changed_to_the_local_figure_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "README.md", "Papyrus Cloud caps uploads at 4 MB.", "Papyrus Cloud caps uploads at 50 MB.")
    err = problems(tree, capsys)
    assert "'50 MB'" in err and "another product" in err and "config.py" in err


def test_a_hosted_window_changed_to_another_figure_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "README.md", "60-second window", "40-second window")
    assert "'40-second'" in problems(tree, capsys)


def test_a_local_sentence_with_the_hosted_figure_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "README.md", "the ceiling is 50 MB", "the ceiling is 4 MB")
    err = problems(tree, capsys)
    assert "'4 MB'" in err and "another product" in err


def test_a_figure_with_no_stated_product_cannot_borrow_a_constant(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "README.md", "Run it locally and the ceiling is 50 MB.", "Uploads are capped at 4 MB.")
    err = problems(tree, capsys)
    assert "'4 MB'" in err and "say Papyrus Cloud, Papyrus Core or Papyrus Dev" in err


def test_the_reviewer_mutations_fail_against_the_real_facts():
    res = cc.parse_results((ROOT / "bench" / "RESULTS.md").read_text())
    ctx = cc.Context(ROOT, res, None, cc.collect_facts(ROOT, res))
    readme = (ROOT / "README.md").read_text()
    hosted = next(s for s in re.split(r"(?<=[.!?])\s+", " ".join(readme.split())) if "caps uploads at" in s)

    def problems_of(sentence: str) -> list[str]:
        claim = cc.Claim("README", "README.md", sentence)
        cc.check_text(ctx, claim, sentence)
        return claim.problems

    assert problems_of(hosted) == []
    assert problems_of(hosted.replace("**4 MB**", "**50 MB**"))
    assert problems_of(hosted.replace("60-second", "40-second"))


# --- the collection cannot shrink silently ----------------------------------


def test_a_missing_named_source_file_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    (tree / "web/lib/plans.ts").unlink()
    assert "source file web/lib/plans.ts is missing" in problems(tree, capsys)


def test_a_homepage_claim_the_parser_cannot_read_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(
        tree,
        "web/lib/claims.ts",
        '    { id: "formats",',
        '    { text: "Late id", id: "late", href: "/formats" },\n    { id: "formats",',
    )
    err = problems(tree, capsys)
    assert "declares 4 claims but 3 were collected" in err and "late" in err


def test_a_required_homepage_claim_that_goes_missing_fails(tmp_path, capsys, monkeypatch):
    tree = written(make_tree(tmp_path))
    monkeypatch.setattr(cc, "REQUIRED_HOMEPAGE_IDS", ("speed", "pdf-text", "no-llm"))
    assert "homepage claim 'no-llm' was not collected" in problems(tree, capsys)


def test_the_real_required_homepage_ids_are_in_claims_ts():
    assert cc.REQUIRED_HOMEPAGE_IDS == ("speed", "pdf-text", "pdf-headings", "no-llm", "limits", "mcp-tools")
    declared = set(re.findall(r'\bid:\s*"([\w-]+)"', (ROOT / "web/lib/claims.ts").read_text()))
    assert set(cc.REQUIRED_HOMEPAGE_IDS) <= declared


def test_a_source_that_yields_no_claims_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    (tree / "README.md").write_text("# Papyrus\n\nA converter.\n")
    err = problems(tree, capsys)
    assert "no claims were collected for README" in err
    assert "benchmark table yielded no claims" in err


# --- formats.json figures are tagged hosted or local ------------------------


def test_a_hosted_pdf_sentence_with_the_local_page_figure_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "README.md", "converts the first 40 pages of a PDF", "converts the first 2,000 pages of a PDF")
    err = problems(tree, capsys)
    assert "'2,000 pages'" in err and "another product" in err and "(local)" in err


def test_a_hosted_word_sentence_with_the_local_file_figure_fails(tmp_path, capsys):
    tree = written(make_tree(tmp_path))
    edit(tree, "README.md", "takes a Word file up to 4 MB", "takes a Word file up to 50 MB")
    err = problems(tree, capsys)
    assert "'50 MB'" in err and "another product" in err


def test_formats_json_splits_hosted_and_locally_and_defaults_to_local(tmp_path):
    tree = make_tree(tmp_path)
    res = cc.parse_results((tree / "bench/RESULTS.md").read_text())
    facts = cc.collect_facts(tree, res)
    pdf = [ev for ev in facts.domains if "PDF (digital)" in ev]
    assert {facts.domains[ev] for ev in pdf} == {"hosted", "local"}
    word = [ev for ev in facts.domains if "Word (DOCX)" in ev]
    assert {facts.domains[ev] for ev in word} == {"local"}


def test_the_real_formats_figures_are_scoped_too():
    res = cc.parse_results((ROOT / "bench" / "RESULTS.md").read_text())
    ctx = cc.Context(ROOT, res, None, cc.collect_facts(ROOT, res))
    readme = (ROOT / "README.md").read_text()
    hosted = next(s for s in re.split(r"(?<=[.!?])\s+", " ".join(readme.split())) if "caps uploads at" in s)
    claim = cc.Claim("README", "README.md", hosted.replace("**40 pages**", "**2,000 pages**"))
    cc.check_text(ctx, claim, claim.text)
    assert claim.problems


def test_a_second_mode_of_a_tool_is_not_dropped_from_best_and_fastest_checks():
    """Marker balanced shares Marker fast's first word; a figure in its column that beats
    Papyrus must still fail the "best text recall" and "fastest median" claims."""
    res = cc.parse_results(
        "| | Papyrus 1.0 | MarkItDown 1.1 | Marker 2.2.1 fast | Marker balanced |\n"
        "|---|---:|---:|---:|---:|\n"
        "| text recall | 95% | 91% | 92% | 97% |\n"
        "| median seconds per document | 0.03 | 0.10 | 6.19 | 0.02 |\n"
    )
    ok, why = cc.rule_best_text_recall(res)
    assert not ok and "Marker balanced" in why
    ok, why = cc.rule_fastest_median(res)
    assert not ok and "Marker balanced" in why


def test_best_text_recall_counts_only_tools_that_converted_every_document():
    res = cc.parse_results(
        "37 real public documents\n\n"
        "| | Papyrus 1.0 | MarkItDown 1.1 | Marker 2.2.1 balanced | MinerU 4.3.0 basic |\n"
        "|---|---:|---:|---:|---:|\n"
        "| converted (of 37 real documents) | 37 | 36 | 15 of 35 accepted | 8 of 8 accepted |\n"
        "| text recall | 95% | 97% | 96% | 94% |\n"
    )
    ok, why = cc.rule_best_text_recall_of_complete(res, 96, 15, 35)
    assert ok, why  # MarkItDown missed a document; Marker balanced is stated as partial
    ok, why = cc.rule_best_text_recall_of_complete(res, 96, 16, 35)
    assert not ok and "15 of 35" in why
    res.rows["text recall"][3] = "99%"  # MinerU converted all it accepts and beats Papyrus
    ok, why = cc.rule_best_text_recall_of_complete(res, 96, 15, 35)
    assert not ok and "MinerU" in why


SAME_MACHINE = (
    "| | Papyrus 1.0 | MarkItDown 1.1 | Docling 2.2 |\n"
    "|---|---:|---:|---:|\n"
    "| table cell recall | 87% | 94% | 95% |\n"
    "| median time vs Papyrus, same machine (Papyrus = 1×) | 1× | 4.3× | 7.1× |\n"
    "| seconds for all 7 PDFs | 55.8 | 30.3 | — (6 of 7 converted) |\n"
)


def test_docling_slower_per_document_is_recomputed_from_the_same_machine_row():
    res = cc.parse_results(SAME_MACHINE)
    ok, why = cc.rule_docling_cells_and_slower_same_machine(res, 7)
    assert ok, why
    assert "7.1×" in why
    for claimed in (6, 8):
        ok, why = cc.rule_docling_cells_and_slower_same_machine(res, claimed)
        assert not ok and "7.1×" in why
    # The PDF-seconds form has nothing to compute from once Docling misses a PDF.
    ok, why = cc.rule_docling_cells_and_slower(res, 7)
    assert not ok and "no PDF seconds" in why
    # Docling's table-cell lead is part of the same sentence.
    res.rows["table cell recall"][1] = "96%"
    ok, why = cc.rule_docling_cells_and_slower_same_machine(res, 7)
    assert not ok and "MarkItDown" in why


def test_docling_same_machine_rule_needs_papyrus_as_the_baseline_and_docling_slower():
    res = cc.parse_results(SAME_MACHINE.replace("| 1× | 4.3× | 7.1× |", "| 1× | 4.3× | 0.8× |"))
    ok, why = cc.rule_docling_cells_and_slower_same_machine(res, 1)
    assert not ok and "not slower" in why
    res = cc.parse_results(SAME_MACHINE.replace("| 1× | 4.3× | 7.1× |", "| 2× | 4.3× | 7.1× |"))
    ok, why = cc.rule_docling_cells_and_slower_same_machine(res, 7)
    assert not ok and "baseline" in why
    res = cc.parse_results(SAME_MACHINE.replace("| median time vs Papyrus", "| median time vs nobody"))
    ok, why = cc.rule_docling_cells_and_slower_same_machine(res, 7)
    assert not ok and "same-machine" in why


def test_the_readme_docling_sentence_is_checked_against_the_same_machine_row():
    res = cc.parse_results((ROOT / "bench" / "RESULTS.md").read_text())
    ctx = cc.Context(ROOT, res, None, cc.collect_facts(ROOT, res))
    readme = " ".join((ROOT / "README.md").read_text().split())
    sentence = next(s for s in re.split(r"(?<=[.!?])\s+", readme) if s.startswith("Docling has the best"))
    assert "per document on the same machine" in sentence

    def problems_of(text: str) -> list[str]:
        claim = cc.Claim("README", "README.md", text)
        cc.check_text(ctx, claim, text)
        return claim.problems

    assert problems_of(sentence) == []
    m = re.search(r"about (\d+)×", sentence)
    wrong = sentence.replace(m.group(0), f"about {int(m.group(1)) + 2}×")
    assert any("same machine" in p for p in problems_of(wrong))


# --- /privacy, /sponsor and /security (spec section 8) ------------------------


def real_tree(tmp: Path) -> Path:
    """A copy of this repository, small enough to copy, so one line can be broken at a time."""
    import shutil

    shutil.copytree(
        ROOT,
        tmp / "repo",
        ignore=shutil.ignore_patterns(
            ".git", ".venv", "node_modules", ".claude", ".next", "superpowers", "__pycache__", ".pytest_cache"
        ),
    )
    return tmp / "repo"


def ledger_groups(root: Path) -> dict[str, list]:
    out: dict[str, list] = {}
    for claim in cc.collect(root):
        out.setdefault(claim.group, []).append(claim)
    return out


def test_the_ledger_covers_privacy_sponsor_and_security():
    groups = ledger_groups(ROOT)
    for group in ("/privacy", "/sponsor", "/security"):
        assert groups.get(group), f"no claims for {group}"
        assert all(c.checked for c in groups[group]), [c.text for c in groups[group] if not c.checked]
    # Every /privacy row of the evidence file is a claim, and every claim has evidence.
    assert len(groups["/privacy"]) >= 30
    assert all(c.evidence for c in groups["/security"] + groups["/sponsor"])


def test_a_security_limit_that_disagrees_with_the_engine_fails(tmp_path, capsys):
    tree = real_tree(tmp_path)
    edit(tree, "web/app/security/page.tsx", '"Files in an archive", "500"', '"Files in an archive", "501"')
    assert cc.main(["--root", str(tree), "--write"]) == 1
    assert "Core default is 500, the page says 501" in capsys.readouterr().err


def test_a_hosted_security_limit_that_cloud_run_does_not_set_fails(tmp_path, capsys):
    tree = real_tree(tmp_path)
    edit(tree, "deploy/cloudrun.sh", "PAPYRUS_MAX_SECONDS=40", "PAPYRUS_MAX_SECONDS=45")
    assert cc.main(["--root", str(tree), "--write"]) == 1
    assert "deploy/cloudrun.sh sets PAPYRUS_MAX_SECONDS=45" in capsys.readouterr().err


def test_a_limit_missing_from_the_security_table_fails(tmp_path, capsys):
    tree = real_tree(tmp_path)
    page = tree / "web/app/security/page.tsx"
    page.write_text(
        "\n".join(line for line in page.read_text().splitlines() if "PAPYRUS_MAX_ASSETS" not in line) + "\n"
    )
    assert cc.main(["--root", str(tree), "--write"]) == 1
    assert "PAPYRUS_MAX_ASSETS" in capsys.readouterr().err


def test_a_sponsor_promise_the_code_does_not_keep_fails(tmp_path, capsys):
    tree = real_tree(tmp_path)
    edit(tree, "web/components/Sponsors.tsx", 'rel="sponsored noopener"', 'rel="noopener"')
    assert cc.main(["--root", str(tree), "--write"]) == 1
    assert 'rel="sponsored"' in capsys.readouterr().err


def test_a_sponsor_in_the_engine_fails(tmp_path, capsys):
    tree = real_tree(tmp_path)
    (tree / "src/papyrus/ads.py").write_text("SPONSOR = 'x'\n")
    assert cc.main(["--root", str(tree), "--write"]) == 1
    assert "mentions 'sponsor'" in capsys.readouterr().err


def test_a_privacy_figure_that_drifts_from_its_source_fails(tmp_path, capsys):
    tree = real_tree(tmp_path)
    edit(tree, "web/lib/privacy.ts", "stops working within 60 seconds", "stops working within 600 seconds")
    assert cc.main(["--root", str(tree), "--write"]) == 1
    assert "'600 seconds' disagrees" in capsys.readouterr().err


def test_a_privacy_evidence_cite_that_no_longer_resolves_fails_the_claim(tmp_path, capsys):
    tree = real_tree(tmp_path)
    edit(tree, "docs/privacy-evidence.md", "web/lib/share.ts:4", "web/lib/share.ts:9999")
    assert cc.main(["--root", str(tree), "--write"]) == 1
    assert "outside the file" in capsys.readouterr().err


HEADINGS_CLAIM = """
    {
      id: "pdf-headings",
      text: "Finds every heading in the benchmark's PDFs",
      href: "/benchmark#results",
      figure: "100%",
      detail: "of their headings found. MarkItDown found none; Docling found them allTAIL.",
    },
"""


def headings_claims(tmp: Path, detail_tail: str, docling_heading: str, docling_secs: str) -> list[str]:
    tree = make_tree(tmp)
    edit(
        tree,
        "web/lib/claims.ts",
        '    { id: "formats"',
        HEADINGS_CLAIM.replace("TAIL", detail_tail) + '    { id: "formats"',
    )
    results = RESULTS_NEW.replace(
        "| PDF heading recall | **100%** | 0% | **100%** |",
        f"| PDF heading recall | **100%** | 0% | {docling_heading} |",
    ).replace(
        "| seconds for all 4 PDFs | **20** | 50 | 100 |",
        f"| seconds for all 4 PDFs | **20** | 50 | {docling_secs} |",
    )
    res = cc.parse_results(results)
    ctx = cc.Context(tree, res, None, cc.collect_facts(tree, res))
    found = [c for c in cc.homepage_claims(ctx) if c.where.endswith("`pdf-headings`")]
    assert len(found) == 1
    return found[0].problems


def test_docling_finding_every_heading_must_name_the_pdfs_it_converted(tmp_path):
    partial = ("100% (3 of 4 converted)", "— (3 of 4 converted)")
    assert headings_claims(tmp_path / "a", "", "100%", "100") == []
    assert any("3 of 4" in p for p in headings_claims(tmp_path / "b", "", *partial))
    assert headings_claims(tmp_path / "c", " in the 3 of 4 PDFs it converted", *partial) == []


def test_a_docling_times_slower_with_no_pdf_seconds_to_compute_it_from_fails(tmp_path):
    partial = ("100% (3 of 4 converted)", "— (3 of 4 converted)")
    tail = " in the 3 of 4 PDFs it converted, about 5 times slower"
    assert headings_claims(tmp_path / "a", ", about 5 times slower", "100%", "100") == []
    assert any("no PDF seconds" in p for p in headings_claims(tmp_path / "b", tail, *partial))
