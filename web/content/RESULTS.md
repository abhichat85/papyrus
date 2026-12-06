# Papyrus vs MarkItDown, Docling, Marker and MinerU

37 real public documents (7 digital PDFs, 1 scanned PDF, and Word, PowerPoint, Excel, HTML and other files), scored against ground truth taken from the source files themselves — never from any tool's output. Run 2026-12-06 on GitHub Actions `ubuntu-latest`, CPU only, every tool in its own job and its own virtual environment; GitHub assigned each job its own machine, and the CPUs differed (below). Each tool's job also ran Papyrus after the tool, on the same machine, so speed against Papyrus is also measured without a difference in CPU (below).

Runners: GitHub assigns a machine to each job, and they differed this run — Papyrus 0.1.0 on Intel(R) Xeon(R) 6975P-C, 4 cores, 15.3 GB RAM; MarkItDown 0.1.9 on AMD EPYC 7763 64-Core Processor, 4 cores, 15.6 GB RAM; Docling 2.156.0, MinerU 4.3.0 basic on AMD EPYC 9V45 96-Core Processor, 4 cores, 15.6 GB RAM; Marker 2.2.1 fast on AMD EPYC 9V74 80-Core Processor, 4 cores, 15.6 GB RAM; Marker 2.2.1 balanced on Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz, 4 cores, 15.6 GB RAM. Compare times with that in mind. Each tool's job also ran Papyrus on the same machine after the tool; the speed ratios against Papyrus below come from that run.

| | Papyrus 0.1.0 | MarkItDown 0.1.9 | Docling 2.156.0 | Marker 2.2.1 fast | Marker 2.2.1 balanced | MinerU 4.3.0 basic |
|---|---:|---:|---:|---:|---:|---:|
| converted (of 37 real documents) | 37 | 36 | 34 | 28 of 35 accepted | 15 of 35 accepted | 8 of 8 accepted |
| text recall | **95%** | 91% | 94% | 92% | 96% | 94% |
| heading recall | 94% | 62% | 91% | 80% | 70% | **99%** |
| table cell recall | 87% | **94%** | 95% | 66% | 69% | — |
| median seconds per document | **0.02** | 0.14 | 0.09 | 2.59 | 3.18 | 21.23 |
| median time vs Papyrus, same machine (Papyrus = 1×) | 1× | 4.4× | 4.7× | 85× | 177× | 8.4× |
| seconds for all 7 PDFs | 56.9 | **30.8** | 451 | 156 | — (0 of 7 converted) | 256 |
| seconds per PDF page | 0.30 | **0.16** | 2.39 | 0.83 | — | 1.35 |
| failures / timeouts | 0 / 0 | 1 / 0 | 3 / 0 | 7 / 0 | 2 / 18 | 0 / 0 |

Recall rows average the documents each tool converted (the scanned PDF has its own row below). Marker and MinerU are PDF-first tools: a format they don't accept is shown as n/a, not as a failure, so their averages cover fewer formats than the other three. Bold marks the best figure in a row among the tools that converted every document it covers.

## By format

| | Papyrus 0.1.0 | MarkItDown 0.1.9 | Docling 2.156.0 | Marker 2.2.1 fast | Marker 2.2.1 balanced | MinerU 4.3.0 basic |
|---|---:|---:|---:|---:|---:|---:|
| **PDF** (7) text recall | **97%** | 71% | 86% | 97% | ✗ 0 of 7 converted | 94% |
| PDF heading recall | **100%** | 0% | **100%** | 98% | ✗ 0 of 7 converted | 99% |
| PDF tables found (no automatic truth) | 86 | 448 | 84 | 155 | — | 81 |
| **Scanned PDF** (1) text recall of a hand-transcribed passage | 0% | ✗ empty output | 83% | **100%** | **100%** | 98% |
| **Word** (9) text / headings / table cells | 100 / 100 / 100% | 100 / 50 / 97% | 100 / 100 / 97% | 87 / 83 / 48% (8 of 9 converted) | 100 / 100 / 10% (5 of 9 converted) | n/a |
| **PowerPoint** (7) text / headings / cells | 97 / 100 / 96% | 100 / 100 / 96% | 96 / 100 / 96% (5 of 7 converted) | 100 / 50 / 100% (4 of 7 converted) | 100 / 50 / 100% (4 of 7 converted) | n/a |
| **Excel** (8) text / table cells | 83 / 82% | 91 / 96% | 90 / 98% (7 of 8 converted) | 85 / 75% (6 of 8 converted) | 90 / 75% (5 of 8 converted) | n/a |
| **HTML** (2) text / headings / cells | 96 / 65 / 56% | 100 / 100 / 60% | 99 / 99 / 67% | 94 / 96 / 28% | ✗ 0 of 2 converted | n/a |
| **Other** (3) text recall | **100%** | **100%** | **100%** | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |

## Speed against Papyrus on the same machine

GitHub gives every job its own machine, so the absolute times in the other tables come from whichever CPU each job got. To compare speed without that difference, each tool's job also installed Papyrus in a separate virtual environment and converted the same corpus with it on the same machine, after the tool had finished (so Papyrus never warmed a cache for the tool). The headline figure is the **ratio of median times**: the tool's median seconds per document divided by Papyrus's, both taken over only the documents that both converted on that machine. Above 1× the tool is slower than Papyrus; below 1×, faster. The median of the per-document ratios (the tool's time on a document divided by Papyrus's time on the same document) is shown beside it. A ratio is called same-machine only when both runs recorded the same CPU.

| tool | against Papyrus, same machine | documents both converted | median seconds, tool / Papyrus | median of per-document ratios | CPU |
|---|---|---:|---:|---:|---|
| MarkItDown 0.1.9 | 4.4× slower | 36 | 0.14 / 0.03 | 1.9× | AMD EPYC 7763 64-Core Processor (both runs) |
| Docling 2.156.0 | 4.7× slower | 34 | 0.09 / 0.02 | 5.1× | AMD EPYC 9V45 96-Core Processor (both runs) |
| Marker 2.2.1 fast | 85× slower | 28 | 2.59 / 0.03 | 58× | AMD EPYC 9V74 80-Core Processor (both runs) |
| Marker 2.2.1 balanced | 177× slower | 15 | 3.18 / 0.02 | 199× | Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz (both runs) |
| MinerU 4.3.0 basic | 8.4× slower | 8 | 21.23 / 2.54 | 6.6× | AMD EPYC 9V45 96-Core Processor (both runs) |

## Seconds per page

Seconds per PDF page, per document: the time to convert it divided by its page count (pages counted with PyMuPDF). [`PROFILE.md`](PROFILE.md) profiles Papyrus alone on generated PDFs from 10 to 500 pages, time and memory per page, on a laptop; the figures here are every tool on the same real documents on the runner.

| document | pages | Papyrus 0.1.0 | MarkItDown 0.1.9 | Docling 2.156.0 | Marker 2.2.1 fast | Marker 2.2.1 balanced | MinerU 4.3.0 basic |
|---|---:|---:|---:|---:|---:|---:|---:|
| attention.pdf | 15 | 0.26 | 0.17 | 3.05 | 1.06 | timeout | 2.65 |
| bert.pdf | 16 | 0.27 | 0.16 | 2.06 | 0.82 | timeout | 1.62 |
| fomc-projections.pdf | 17 | 0.18 | 0.10 | 2.74 | 0.80 | timeout | 0.70 |
| gpt3.pdf | 75 | 0.32 | 0.09 | 2.72 | 0.89 | timeout | 1.19 |
| irs-f1040.pdf | 2 | 1.04 | 0.32 | 3.55 | 1.08 | timeout | 5.20 |
| irs-fw4.pdf | 5 | 0.63 | 0.81 | 6.82 | 0.68 | timeout | 3.32 |
| irs-p15.pdf | 59 | 0.28 | 0.21 | 1.37 | 0.70 | timeout | 1.05 |
| scanned-telegram-1965.pdf (scanned) | 1 | 0.08 | ✗ | 4.70 | 0.54 | 184.69 | 2.59 |

## Failures and timeouts

Every document a tool accepted and did not convert, grouped by error. (The two deliberately corrupt fuzzer files are left out: refusing them is correct.)

- **Papyrus 0.1.0**: none.
- **MarkItDown 0.1.9**: `empty output` — 1 of 37 documents: scanned-telegram-1965.pdf
- **Docling 2.156.0**: `empty output` — 3 of 37 documents: SmartArt.pptx, npe.xlsx, sample_pptx_grouping_issues.pptx
- **Marker 2.2.1 fast**: `TypeError: 'NoneType' object is not iterable` (raised at `processors/sectionheader.py:46 in __call__`) — 6 of 35 documents: 51187.pptx, SmartArt.pptx, issue_51265_2.docx, npe.xlsx, pride-and-prejudice.epub, sample_pptx_grouping_issues.pptx
- **Marker 2.2.1 fast**: `RuntimeError: Failed to convert corpus/WithChartSheet.xlsx to PDF: 'Chartsheet' object has no attribute 'merged_cells'` (raised at `providers/spreadsheet.py:46 in __init__`) — 1 of 35 documents: WithChartSheet.xlsx
- **Marker 2.2.1 balanced**: `empty output` — 1 of 35 documents: 51187.pptx
- **Marker 2.2.1 balanced**: `timeout: worker killed after 330s (stuck past the alarm)` — 18 of 35 documents: NumberFormatTests.xlsx, SmartArt.pptx, attention.pdf, bert.pdf, bib-chernigovka.netdo.ru_download_docs_17459.docx, chartex.docx, fomc-projections.pdf, form_footnotes.docx and 10 more
- **Marker 2.2.1 balanced**: `RuntimeError: Failed to convert corpus/WithChartSheet.xlsx to PDF: 'Chartsheet' object has no attribute 'merged_cells'` (raised at `providers/spreadsheet.py:46 in __init__`) — 1 of 35 documents: WithChartSheet.xlsx
- **MinerU 4.3.0 basic**: none.

## Versions and modes

- **Papyrus** 0.1.0 — this repository, commit `b92e3265ba37`; default options (OCR is opt-in, so off).
- **MarkItDown** 0.1.9 — `markitdown[all]`, default options.
- **Docling** 2.156.0 — default pipeline, on CPU.
- **Marker** 2.2.1 — `mode=fast`: in-process layout and OCR models (ONNX), no vision-language model.
- **Marker** 2.2.1 — `mode=balanced`: the same, plus Marker's local Surya vision-language model for tables, equations and scanned pages, served by llama.cpp on the runner's CPU.
- **MinerU** 4.3.0 — `tier=basic`: small layout, OCR, formula and table models (ONNX on CPU), no VLM.

Every version is pinned in [`requirements/`](requirements/) (Papyrus installs from the repository), and the workflow is [`.github/workflows/bench.yml`](../.github/workflows/bench.yml).

## Method

- **Corpus:** [`corpus.json`](corpus.json) — arXiv papers, IRS forms and Publication 15, Federal Reserve projections, a scanned 1965 telegram from the National Archives, Apache POI's user-reported Word/PowerPoint/Excel files, Wikipedia and Python docs pages, an EPUB, a notebook and a large CSV. The corpus stores links, not files.
- **Ground truth** (`score.py`): Word heading styles and table cells (python-docx, merged cells counted once); PowerPoint slide titles and tables (python-pptx); every Excel cell (openpyxl, cached values); HTML `h1`–`h6` and `<td>/<th>`; for digital PDFs, text from `pdftotext` (Poppler, which no tool here uses) and headings from the PDF's own bookmarks. PDF tables have no automatic truth and are reported as counts.
- **Scanned PDF** (`scanned-telegram-1965.pdf`): an image with no text layer, so there is no automatic truth. Its truth is a passage of 145 words transcribed by hand from the page and kept in `corpus.json`; the score is the share of those words in the output. Papyrus has opt-in OCR (`papyrus-engine[ocr]` with Tesseract), but like every tool here it ran with its default settings, so OCR was off: this row shows what each tool does with a scan out of the box.
- **Metrics:** text recall = share of the reference's words present (multiset of lowercase alphanumeric tokens); heading recall = share of true headings present as Markdown headings; table cell recall = share of non-empty true cells present inside a Markdown table. YAML frontmatter and HTML comments are stripped from every output first, so no tool is credited for metadata.
- **Timing:** each tool is loaded once and warmed up on a small file first (model loading and downloads are not counted): the smallest Word file, or for Marker and MinerU the smallest PDF. Then each document runs alone with a 300 s limit; past it, the document is a timeout. The tool runs in a worker process: one stuck where the limit's alarm can't reach (native code) is killed and restarted, and one that crashes fails only that document.

What the numbers say about Papyrus, where it loses and why, and the bugs the benchmark found in it are in [`ANALYSIS.md`](ANALYSIS.md).

## Caveats

The corpus is small, chosen for variety, not size. A GitHub runner is slower than a laptop, so absolute seconds are higher than a desktop's; the speed ratios against Papyrus are same-machine: each tool's job also converted the corpus with Papyrus on the same machine, after the tool ("Speed against Papyrus on the same machine"), so those ratios include no difference in CPU. The absolute times in the other rows come from each job's own machine, and those CPUs differed (Papyrus 0.1.0 on Intel(R) Xeon(R) 6975P-C; MarkItDown 0.1.9 on AMD EPYC 7763 64-Core Processor; Docling 2.156.0, MinerU 4.3.0 basic on AMD EPYC 9V45 96-Core Processor; Marker 2.2.1 fast on AMD EPYC 9V74 80-Core Processor; Marker 2.2.1 balanced on Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz), so comparing absolute times across columns includes the difference between CPUs. Recall and the other scores do not depend on the CPU. Every tool ran on CPU; Docling, Marker and MinerU would all be much faster on a GPU, and Marker balanced is meant for one. Recall measures what survives, not reading order or Markdown quality beyond headings and tables. The observations in [`ANALYSIS.md`](ANALYSIS.md) are written by hand and may lag a fresh run of these tables.

## Reproduce

Run the **Benchmark** workflow by hand (`workflow_dispatch`); it uploads this report. Locally, each tool in its own venv:

```sh
python bench/fetch.py corpus/
python bench/convert_all.py papyrus corpus/ out/      # venv: pip install .
python bench/convert_all.py marker-fast corpus/ out/  # venv: -r bench/requirements/marker.txt
python bench/score.py corpus/ out/ RESULTS.md
```

## Every document

| document | Papyrus 0.1.0 | MarkItDown 0.1.9 | Docling 2.156.0 | Marker 2.2.1 fast | Marker 2.2.1 balanced | MinerU 4.3.0 basic |
|---|---|---|---|---|---|---|
| 51187.pptx | 0 tbl · 0.1s | 0 tbl · 0.0s | 0 tbl · 0.0s | ✗ TypeError: 'NoneType' object is not iter | ✗ empty output | n/a |
| AverageTaxRates.xlsx | text 31% · cells 99% · 9 tbl · 0.2s | text 80% · cells 99% · 3 tbl · 0.3s | text 36% · cells 98% · 16 tbl · 0.1s | text 71% · cells 95% · 14 tbl · 8.6s | text 71% · cells 95% · 14 tbl · 15.3s | n/a |
| Bug51170.docx | text 100% · 0 tbl · 0.1s | text 100% · 0 tbl · 0.1s | text 100% · 0 tbl · 0.1s | text 98% · 0 tbl · 2.1s | text 98% · 0 tbl · 2.5s | n/a |
| DataTableCities.xlsx | text 95% · cells 99% · 4 tbl · 0.0s | text 97% · cells 100% · 3 tbl · 0.1s | text 100% · cells 100% · 9 tbl · 0.0s | text 77% · cells 79% · 7 tbl · 2.2s | text 77% · cells 79% · 7 tbl · 2.8s | n/a |
| Excel_file_with_trash_item.xlsx | text 80% · cells 88% · 1 tbl · 0.0s | text 80% · cells 88% · 1 tbl · 0.5s | text 100% · cells 100% · 1 tbl · 0.2s | text 100% · cells 100% · 49 tbl · 38.4s | text 100% · cells 100% · 49 tbl · 51.8s | n/a |
| IllustrativeCases.docx | text 100% · h 100% · cells 100% · 8 tbl · 0.0s | text 100% · h 0% · cells 100% · 8 tbl · 0.4s | text 100% · h 100% · cells 100% · 8 tbl · 0.1s | text 100% · h 100% · cells 10% · 11 tbl · 4.3s | text 100% · h 100% · cells 10% · 11 tbl · 5.1s | n/a |
| MultipleBodyBug.docx | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.1s | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.3s | text 100% · 0 tbl · 0.5s | n/a |
| NumberFormatTests.xlsx | text 100% · cells 88% · 11 tbl · 0.0s | text 84% · cells 86% · 2 tbl · 0.2s | text 100% · cells 88% · 11 tbl · 0.0s | text 62% · cells 77% · 18 tbl · 14.9s | ✗ timeout: worker killed after 330s (stuck | n/a |
| RepeatingRowsCols.xlsx | text 100% · cells 100% · 4 tbl · 0.0s | text 100% · cells 100% · 4 tbl · 0.0s | text 100% · cells 100% · 4 tbl · 0.0s | text 100% · cells 100% · 4 tbl · 0.8s | text 100% · cells 100% · 4 tbl · 4.6s | n/a |
| SampleShow.pptx | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 50% · 0 tbl · 0.5s | text 100% · h 50% · 0 tbl · 0.9s | n/a |
| SmartArt.pptx | 0 tbl · 0.0s | 0 tbl · 0.0s | ✗ empty output | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |
| WithChartSheet.xlsx | text 72% · cells 100% · 6 tbl · 0.0s | text 95% · cells 100% · 6 tbl · 0.1s | text 95% · cells 100% · 7 tbl · 0.0s | ✗ RuntimeError: Failed to convert corpus/W | ✗ RuntimeError: Failed to convert corpus/W | n/a |
| attention.pdf | text 99% · h 100% · 4 tbl · 3.8s | text 27% · h 0% · 13 tbl · 2.6s | text 94% · h 100% · 4 tbl · 45.8s | text 97% · h 95% · 11 tbl · 15.8s | ✗ timeout: worker killed after 330s (stuck | text 95% · h 100% · 4 tbl · 39.8s |
| bar-chart.pptx | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 0% · 0 tbl · 0.1s | text 100% · h 0% · 0 tbl · 3.1s | n/a |
| bert.pdf | text 99% · 6 tbl · 4.3s | text 67% · 134 tbl · 2.6s | text 97% · 8 tbl · 32.9s | text 98% · 14 tbl · 13.1s | ✗ timeout: worker killed after 330s (stuck | text 97% · 8 tbl · 25.9s |
| bib-chernigovka.netdo.ru_download_docs_17459.doc | text 100% · cells 100% · 1 tbl · 0.1s | text 100% · cells 100% · 1 tbl · 1.7s | text 100% · cells 100% · 1 tbl · 0.7s | text 100% · cells 99% · 32 tbl · 15.1s | ✗ timeout: worker killed after 330s (stuck | n/a |
| bug58144-headers-footers-2007.pptx | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 83% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.4s | text 100% · h 100% · 0 tbl · 3.2s | n/a |
| chartex.docx | text 100% · 4 tbl · 0.0s | text 100% · 0 tbl · 0.1s | text 100% · 4 tbl · 0.0s | text 0% · 0 tbl · 0.4s | ✗ timeout: worker killed after 330s (stuck | n/a |
| clusterfuzz-testcase-minimized-POIXSLFFuzzer-547 | ✗ ParseError: Could not open archive: Bad  | ✗ FileConversionException: File conversion | ✗ ConversionError: Conversion failed for:  | ✗ ValueError: Error converting PPTX to PDF | ✗ ValueError: Error converting PPTX to PDF | n/a |
| clusterfuzz-testcase-minimized-POIXWPFFuzzer-612 | ✗ ParseError: Could not open archive: Bad  | ✗ FileConversionException: File conversion | ✗ ConversionError: Conversion failed for:  | ✗ RuntimeError: Failed to convert corpus/c | ✗ RuntimeError: Failed to convert corpus/c | n/a |
| commentTest.xlsx | text 100% · cells 0% · 0 tbl · 0.0s | text 100% · cells 100% · 1 tbl · 0.0s | text 100% · cells 100% · 2 tbl · 0.0s | text 100% · cells 0% · 0 tbl · 0.4s | text 100% · cells 0% · 0 tbl · 3.4s | n/a |
| fomc-projections.pdf | text 91% · 2 tbl · 3.1s | text 72% · 21 tbl · 1.8s | text 63% · 2 tbl · 46.7s | text 93% · 20 tbl · 13.7s | ✗ timeout: worker killed after 330s (stuck | text 78% · 2 tbl · 12.0s |
| form_footnotes.docx | text 100% · h 100% · cells 100% · 6 tbl · 0.0s | text 100% · h 50% · cells 90% · 6 tbl · 0.2s | text 100% · h 100% · cells 90% · 5 tbl · 0.1s | text 100% · h 50% · cells 36% · 7 tbl · 3.0s | ✗ timeout: worker killed after 330s (stuck | n/a |
| gdp.csv | text 100% · cells 100% · 1 tbl · 0.1s | text 100% · cells 100% · 1 tbl · 0.2s | text 100% · cells 100% · 1 tbl · 0.9s | n/a | n/a | n/a |
| gpt3.pdf | text 100% · h 100% · 51 tbl · 24.2s | text 36% · h 0% · 173 tbl · 6.7s | text 97% · h 100% · 51 tbl · 203.9s | text 100% · h 100% · 78 tbl · 66.9s | ✗ timeout: worker killed after 330s (stuck | text 94% · h 100% · 44 tbl · 89.5s |
| heading123.docx | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.3s | text 100% · h 100% · 0 tbl · 3.5s | n/a |
| irs-f1040.pdf | text 94% · 1 tbl · 2.1s | text 99% · 15 tbl · 0.6s | text 53% · 0 tbl · 7.1s | text 95% · 3 tbl · 2.2s | ✗ timeout: worker killed after 330s (stuck | text 96% · 2 tbl · 10.4s |
| irs-fw4.pdf | text 100% · 7 tbl · 3.1s | text 100% · 0 tbl · 4.0s | text 99% · 3 tbl · 34.1s | text 99% · 8 tbl · 3.4s | ✗ timeout: worker killed after 330s (stuck | text 98% · 9 tbl · 16.6s |
| irs-p15.pdf | text 99% · h 100% · 15 tbl · 16.3s | text 98% · h 0% · 92 tbl · 12.6s | text 100% · h 100% · 16 tbl · 80.6s | text 99% · h 97% · 21 tbl · 41.4s | ✗ timeout: worker killed after 330s (stuck | text 99% · h 97% · 12 tbl · 61.8s |
| issue_51265_2.docx | 0 tbl · 0.0s | 0 tbl · 0.0s | 0 tbl · 0.1s | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |
| npe.xlsx | 0 tbl · 0.0s | 2 tbl · 0.0s | ✗ empty output | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |
| numpy-types.ipynb | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 0% · 1 tbl · 0.1s | n/a | n/a | n/a |
| pride-and-prejudice.epub | 2 tbl · 0.2s | 2 tbl · 0.5s | 2 tbl · 1.1s | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |
| python-csv-docs.html | text 94% · h 38% · 0 tbl · 0.1s | text 100% · h 100% · 2 tbl · 0.1s | text 99% · h 100% · 0 tbl · 0.2s | text 96% · h 94% · 0 tbl · 5.2s | ✗ timeout: worker killed after 330s (stuck | n/a |
| sample_pptx_grouping_issues.pptx | 0 tbl · 0.0s | 0 tbl · 0.0s | ✗ empty output | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |
| scanned-telegram-1965.pdf | text 0% · 0 tbl · 0.1s | ✗ empty output | text 83% · 0 tbl · 4.7s | text 100% · 0 tbl · 0.5s | text 100% · 3 tbl · 184.7s | text 98% · 3 tbl · 2.6s |
| table_test2.pptx | text 89% · cells 96% · 1 tbl · 0.0s | text 100% · cells 96% · 2 tbl · 0.0s | text 100% · cells 96% · 2 tbl · 0.0s | text 100% · cells 100% · 1 tbl · 0.5s | text 100% · cells 100% · 1 tbl · 2.4s | n/a |
| testComment.docx | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.2s | text 100% · 0 tbl · 0.4s | n/a |
| wikipedia-pdf.html | text 98% · h 92% · cells 56% · 6 tbl · 0.2s | text 100% · h 100% · cells 60% · 6 tbl · 0.5s | text 99% · h 97% · cells 67% · 6 tbl · 1.0s | text 92% · h 97% · cells 28% · 2 tbl · 22.0s | ✗ timeout: worker killed after 330s (stuck | n/a |


## A different category: AI-assisted services

LlamaParse, Reducto and Mistral OCR are hosted services that send each document to their own models. They are not in the tables above because they don't run under this method: locally, on the same CPU runner, with no document leaving it. Marker balanced is in the tables because it does run that way — its vision-language model runs on the runner itself.
