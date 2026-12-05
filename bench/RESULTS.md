# Papyrus vs MarkItDown, Docling, Marker and MinerU

37 real public documents (7 digital PDFs, 1 scanned PDF, and Word, PowerPoint, Excel, HTML and other files), scored against ground truth taken from the source files themselves — never from any tool's output. Run 2026-12-06 on GitHub Actions `ubuntu-latest`, CPU only, every tool in its own job and its own virtual environment; GitHub assigned each job its own machine, and the CPUs differed (below).

Runners: GitHub assigns a machine to each job, and they differed this run — Papyrus 0.1.0, Marker 2.2.1 balanced, MinerU 4.3.0 basic on AMD EPYC 7763 64-Core Processor, 4 cores, 15.6 GB RAM; MarkItDown 0.1.9 on AMD EPYC 9V74 80-Core Processor, 4 cores, 15.6 GB RAM; Docling 2.156.0 on AMD EPYC 9V45 96-Core Processor, 4 cores, 15.6 GB RAM; Marker 2.2.1 fast on Intel(R) Xeon(R) 6975P-C, 4 cores, 15.3 GB RAM. Compare times with that in mind.

| | Papyrus 0.1.0 | MarkItDown 0.1.9 | Docling 2.156.0 | Marker 2.2.1 fast | Marker 2.2.1 balanced | MinerU 4.3.0 basic |
|---|---:|---:|---:|---:|---:|---:|
| converted (of 37 real documents) | 37 | 36 | 34 | 28 of 35 accepted | 15 of 35 accepted | 8 of 8 accepted |
| text recall | **95%** | 91% | 94% | 92% | 96% | 94% |
| heading recall | 94% | 62% | 91% | 80% | 70% | **99%** |
| table cell recall | 87% | **94%** | 95% | 66% | 69% | — |
| median seconds per document | **0.03** | 0.10 | 0.11 | 6.19 | 3.42 | 46.37 |
| seconds for all 7 PDFs | 80.2 | **22.3** | 464 | 446 | — (0 of 7 converted) | 553 |
| seconds per PDF page | 0.42 | **0.12** | 2.46 | 2.36 | — | 2.93 |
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

## Seconds per page

Seconds per PDF page, per document: the time to convert it divided by its page count (pages counted with PyMuPDF). [`PROFILE.md`](PROFILE.md) profiles Papyrus alone on generated PDFs from 10 to 500 pages, time and memory per page, on a laptop; the figures here are every tool on the same real documents on the runner.

| document | pages | Papyrus 0.1.0 | MarkItDown 0.1.9 | Docling 2.156.0 | Marker 2.2.1 fast | Marker 2.2.1 balanced | MinerU 4.3.0 basic |
|---|---:|---:|---:|---:|---:|---:|---:|
| attention.pdf | 15 | 0.35 | 0.12 | 2.93 | 3.18 | timeout | 5.59 |
| bert.pdf | 16 | 0.39 | 0.11 | 2.14 | 2.57 | timeout | 3.59 |
| fomc-projections.pdf | 17 | 0.26 | 0.07 | 2.81 | 2.51 | timeout | 1.60 |
| gpt3.pdf | 75 | 0.47 | 0.07 | 2.82 | 2.56 | timeout | 2.69 |
| irs-f1040.pdf | 2 | 1.48 | 0.22 | 3.64 | 3.33 | timeout | 11.09 |
| irs-fw4.pdf | 5 | 0.88 | 0.57 | 7.04 | 1.76 | timeout | 7.06 |
| irs-p15.pdf | 59 | 0.37 | 0.16 | 1.43 | 1.83 | timeout | 2.12 |
| scanned-telegram-1965.pdf (scanned) | 1 | 0.12 | ✗ | 4.83 | 1.42 | 150.40 | 5.86 |

## Failures and timeouts

Every document a tool accepted and did not convert, grouped by error. (The two deliberately corrupt fuzzer files are left out: refusing them is correct.)

- **Papyrus 0.1.0**: none.
- **MarkItDown 0.1.9**: `empty output` — 1 of 37 documents: scanned-telegram-1965.pdf
- **Docling 2.156.0**: `empty output` — 3 of 37 documents: SmartArt.pptx, npe.xlsx, sample_pptx_grouping_issues.pptx
- **Marker 2.2.1 fast**: `TypeError: 'NoneType' object is not iterable` (raised at `processors/sectionheader.py:46 in __call__`) — 6 of 35 documents: 51187.pptx, SmartArt.pptx, issue_51265_2.docx, npe.xlsx, pride-and-prejudice.epub, sample_pptx_grouping_issues.pptx
- **Marker 2.2.1 fast**: `RuntimeError: Failed to convert corpus/WithChartSheet.xlsx to PDF: 'Chartsheet' object has no attribute 'merged_cells'` (raised at `providers/spreadsheet.py:46 in __init__`) — 1 of 35 documents: WithChartSheet.xlsx
- **Marker 2.2.1 balanced**: `empty output` — 1 of 35 documents: 51187.pptx
- **Marker 2.2.1 balanced**: `timeout: worker killed after 330s (stuck past the alarm)` — 17 of 35 documents: NumberFormatTests.xlsx, SmartArt.pptx, attention.pdf, bert.pdf, bib-chernigovka.netdo.ru_download_docs_17459.docx, chartex.docx, fomc-projections.pdf, form_footnotes.docx and 9 more
- **Marker 2.2.1 balanced**: `RuntimeError: Failed to convert corpus/WithChartSheet.xlsx to PDF: 'Chartsheet' object has no attribute 'merged_cells'` (raised at `providers/spreadsheet.py:46 in __init__`) — 1 of 35 documents: WithChartSheet.xlsx
- **Marker 2.2.1 balanced**: `timeout after 300s` — 1 of 35 documents: npe.xlsx
- **MinerU 4.3.0 basic**: none.

## Versions and modes

- **Papyrus** 0.1.0 — this repository, commit `1c576f2db9da`; default options (OCR is opt-in, so off).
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

The corpus is small, chosen for variety, not size. A GitHub runner is slower than a laptop, so absolute seconds are higher than a desktop's; every tool ran in its own job and GitHub assigned the machines, which did not all have the same CPU (Papyrus 0.1.0, Marker 2.2.1 balanced, MinerU 4.3.0 basic on AMD EPYC 7763 64-Core Processor; MarkItDown 0.1.9 on AMD EPYC 9V74 80-Core Processor; Docling 2.156.0 on AMD EPYC 9V45 96-Core Processor; Marker 2.2.1 fast on Intel(R) Xeon(R) 6975P-C). Speed comparisons are across different CPUs, so a ratio between two tools includes the difference between their CPUs; recall and the other scores do not depend on the CPU. Every tool ran on CPU; Docling, Marker and MinerU would all be much faster on a GPU, and Marker balanced is meant for one. Recall measures what survives, not reading order or Markdown quality beyond headings and tables. The observations in [`ANALYSIS.md`](ANALYSIS.md) are written by hand and may lag a fresh run of these tables.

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
| AverageTaxRates.xlsx | text 31% · cells 99% · 9 tbl · 0.2s | text 80% · cells 99% · 3 tbl · 0.2s | text 36% · cells 98% · 16 tbl · 0.1s | text 71% · cells 95% · 14 tbl · 20.6s | text 71% · cells 95% · 14 tbl · 16.4s | n/a |
| Bug51170.docx | text 100% · 0 tbl · 0.1s | text 100% · 0 tbl · 0.1s | text 100% · 0 tbl · 0.0s | text 98% · 0 tbl · 3.2s | text 98% · 0 tbl · 2.9s | n/a |
| DataTableCities.xlsx | text 95% · cells 99% · 4 tbl · 0.0s | text 97% · cells 100% · 3 tbl · 0.0s | text 100% · cells 100% · 9 tbl · 0.0s | text 77% · cells 79% · 7 tbl · 5.1s | text 77% · cells 79% · 7 tbl · 2.8s | n/a |
| Excel_file_with_trash_item.xlsx | text 80% · cells 88% · 1 tbl · 0.1s | text 80% · cells 88% · 1 tbl · 0.4s | text 100% · cells 100% · 1 tbl · 0.2s | text 100% · cells 100% · 49 tbl · 95.5s | text 100% · cells 100% · 49 tbl · 56.9s | n/a |
| IllustrativeCases.docx | text 100% · h 100% · cells 100% · 8 tbl · 0.0s | text 100% · h 0% · cells 100% · 8 tbl · 0.3s | text 100% · h 100% · cells 100% · 8 tbl · 0.1s | text 100% · h 100% · cells 10% · 11 tbl · 8.4s | text 100% · h 100% · cells 10% · 11 tbl · 5.8s | n/a |
| MultipleBodyBug.docx | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.1s | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 1.8s | text 100% · 0 tbl · 0.5s | n/a |
| NumberFormatTests.xlsx | text 100% · cells 88% · 11 tbl · 0.0s | text 84% · cells 86% · 2 tbl · 0.1s | text 100% · cells 88% · 11 tbl · 0.0s | text 62% · cells 77% · 18 tbl · 39.5s | ✗ timeout: worker killed after 330s (stuck | n/a |
| RepeatingRowsCols.xlsx | text 100% · cells 100% · 4 tbl · 0.0s | text 100% · cells 100% · 4 tbl · 0.0s | text 100% · cells 100% · 4 tbl · 0.0s | text 100% · cells 100% · 4 tbl · 1.9s | text 100% · cells 100% · 4 tbl · 4.5s | n/a |
| SampleShow.pptx | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 50% · 0 tbl · 1.7s | text 100% · h 50% · 0 tbl · 0.8s | n/a |
| SmartArt.pptx | 0 tbl · 0.0s | 0 tbl · 0.0s | ✗ empty output | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |
| WithChartSheet.xlsx | text 72% · cells 100% · 6 tbl · 0.0s | text 95% · cells 100% · 6 tbl · 0.1s | text 95% · cells 100% · 7 tbl · 0.0s | ✗ RuntimeError: Failed to convert corpus/W | ✗ RuntimeError: Failed to convert corpus/W | n/a |
| attention.pdf | text 99% · h 100% · 4 tbl · 5.2s | text 27% · h 0% · 13 tbl · 1.9s | text 94% · h 100% · 4 tbl · 44.0s | text 97% · h 95% · 11 tbl · 47.6s | ✗ timeout: worker killed after 330s (stuck | text 95% · h 100% · 4 tbl · 83.9s |
| bar-chart.pptx | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 100% · 1 tbl · 0.3s | text 100% · h 0% · 0 tbl · 1.1s | text 100% · h 0% · 0 tbl · 3.4s | n/a |
| bert.pdf | text 99% · 6 tbl · 6.2s | text 67% · 134 tbl · 1.8s | text 97% · 8 tbl · 34.3s | text 98% · 14 tbl · 41.1s | ✗ timeout: worker killed after 330s (stuck | text 97% · 8 tbl · 57.4s |
| bib-chernigovka.netdo.ru_download_docs_17459.doc | text 100% · cells 100% · 1 tbl · 0.1s | text 100% · cells 100% · 1 tbl · 1.4s | text 100% · cells 100% · 1 tbl · 0.7s | text 100% · cells 99% · 32 tbl · 32.4s | ✗ timeout: worker killed after 330s (stuck | n/a |
| bug58144-headers-footers-2007.pptx | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 83% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 1.0s | text 100% · h 100% · 0 tbl · 3.1s | n/a |
| chartex.docx | text 100% · 4 tbl · 0.0s | text 100% · 0 tbl · 0.0s | text 100% · 4 tbl · 0.0s | text 0% · 0 tbl · 0.7s | ✗ timeout: worker killed after 330s (stuck | n/a |
| clusterfuzz-testcase-minimized-POIXSLFFuzzer-547 | ✗ ParseError: Could not open archive: Bad  | ✗ FileConversionException: File conversion | ✗ ConversionError: Conversion failed for:  | ✗ ValueError: Error converting PPTX to PDF | ✗ ValueError: Error converting PPTX to PDF | n/a |
| clusterfuzz-testcase-minimized-POIXWPFFuzzer-612 | ✗ ParseError: Could not open archive: Bad  | ✗ FileConversionException: File conversion | ✗ ConversionError: Conversion failed for:  | ✗ RuntimeError: Failed to convert corpus/c | ✗ RuntimeError: Failed to convert corpus/c | n/a |
| commentTest.xlsx | text 100% · cells 0% · 0 tbl · 0.0s | text 100% · cells 100% · 1 tbl · 0.0s | text 100% · cells 100% · 2 tbl · 0.0s | text 100% · cells 0% · 0 tbl · 0.9s | text 100% · cells 0% · 0 tbl · 3.5s | n/a |
| fomc-projections.pdf | text 91% · 2 tbl · 4.3s | text 72% · 21 tbl · 1.2s | text 63% · 2 tbl · 47.8s | text 93% · 20 tbl · 42.7s | ✗ timeout: worker killed after 330s (stuck | text 78% · 2 tbl · 27.2s |
| form_footnotes.docx | text 100% · h 100% · cells 100% · 6 tbl · 0.0s | text 100% · h 50% · cells 90% · 6 tbl · 0.2s | text 100% · h 100% · cells 90% · 5 tbl · 0.1s | text 100% · h 50% · cells 36% · 7 tbl · 5.7s | ✗ timeout: worker killed after 330s (stuck | n/a |
| gdp.csv | text 100% · cells 100% · 1 tbl · 0.1s | text 100% · cells 100% · 1 tbl · 0.1s | text 100% · cells 100% · 1 tbl · 0.9s | n/a | n/a | n/a |
| gpt3.pdf | text 100% · h 100% · 51 tbl · 35.5s | text 36% · h 0% · 173 tbl · 4.9s | text 97% · h 100% · 51 tbl · 211.1s | text 100% · h 100% · 78 tbl · 191.7s | ✗ timeout: worker killed after 330s (stuck | text 94% · h 100% · 44 tbl · 201.9s |
| heading123.docx | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.4s | text 100% · h 100% · 0 tbl · 4.0s | n/a |
| irs-f1040.pdf | text 94% · 1 tbl · 3.0s | text 99% · 15 tbl · 0.4s | text 53% · 0 tbl · 7.3s | text 95% · 3 tbl · 6.7s | ✗ timeout: worker killed after 330s (stuck | text 96% · 2 tbl · 22.2s |
| irs-fw4.pdf | text 100% · 7 tbl · 4.4s | text 100% · 0 tbl · 2.9s | text 99% · 3 tbl · 35.2s | text 99% · 8 tbl · 8.8s | ✗ timeout: worker killed after 330s (stuck | text 98% · 9 tbl · 35.3s |
| irs-p15.pdf | text 99% · h 100% · 15 tbl · 21.6s | text 98% · h 0% · 92 tbl · 9.2s | text 100% · h 100% · 16 tbl · 84.6s | text 99% · h 97% · 21 tbl · 107.7s | ✗ timeout: worker killed after 330s (stuck | text 99% · h 97% · 12 tbl · 125.3s |
| issue_51265_2.docx | 0 tbl · 0.0s | 0 tbl · 0.0s | 0 tbl · 0.2s | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |
| npe.xlsx | 0 tbl · 0.0s | 2 tbl · 0.0s | ✗ empty output | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout after 300s | n/a |
| numpy-types.ipynb | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 0% · 1 tbl · 0.1s | n/a | n/a | n/a |
| pride-and-prejudice.epub | 2 tbl · 0.3s | 2 tbl · 0.3s | 2 tbl · 1.1s | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |
| python-csv-docs.html | text 94% · h 38% · 0 tbl · 0.2s | text 100% · h 100% · 2 tbl · 0.1s | text 99% · h 100% · 0 tbl · 0.2s | text 96% · h 94% · 0 tbl · 8.7s | ✗ timeout: worker killed after 330s (stuck | n/a |
| sample_pptx_grouping_issues.pptx | 0 tbl · 0.0s | 0 tbl · 0.0s | ✗ empty output | ✗ TypeError: 'NoneType' object is not iter | ✗ timeout: worker killed after 330s (stuck | n/a |
| scanned-telegram-1965.pdf | text 0% · 0 tbl · 0.1s | ✗ empty output | text 83% · 0 tbl · 4.8s | text 100% · 0 tbl · 1.4s | text 100% · 3 tbl · 150.4s | text 98% · 3 tbl · 5.9s |
| table_test2.pptx | text 89% · cells 96% · 1 tbl · 0.0s | text 100% · cells 96% · 2 tbl · 0.0s | text 100% · cells 96% · 2 tbl · 0.0s | text 100% · cells 100% · 1 tbl · 1.2s | text 100% · cells 100% · 1 tbl · 2.9s | n/a |
| testComment.docx | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 1.4s | text 100% · 0 tbl · 0.4s | n/a |
| wikipedia-pdf.html | text 98% · h 92% · cells 56% · 6 tbl · 0.3s | text 100% · h 100% · cells 60% · 6 tbl · 0.3s | text 99% · h 97% · cells 67% · 6 tbl · 0.7s | text 92% · h 97% · cells 28% · 2 tbl · 41.7s | ✗ timeout: worker killed after 330s (stuck | n/a |


## A different category: AI-assisted services

LlamaParse, Reducto and Mistral OCR are hosted services that send each document to their own models. They are not in the tables above because they don't run under this method: locally, on the same CPU runner, with no document leaving it. Marker balanced is in the tables because it does run that way — its vision-language model runs on the runner itself.
