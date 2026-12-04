# Papyrus vs MarkItDown vs Docling

35 real public documents, scored against ground truth taken from the
source files themselves — never from any tool's output. Run 2026-12-05 on
an Apple-silicon laptop (CPU only).

| | Papyrus 0.1.0 | MarkItDown 0.1.5 | Docling 2.156.0 |
|---|---:|---:|---:|
| converted (of 35) | **35** | **35** | 31 |
| text recall | 94% | **96%** | 94% |
| heading recall | 89% | 62% | **100%** |
| table cell recall | 87% | 94% | **96%** |
| median seconds per document | **0.01** | 0.29 | 0.21 |
| seconds for all 7 PDFs | **44** | 129 | 740 |

**Read it this way:** Docling is the most thorough and by far the slowest
on PDFs (17× Papyrus). MarkItDown is fast and keeps the words but throws
away structure — 0% of PDF headings, and no PDF tables at all. Papyrus
keeps the structure at near-Docling quality on Word and PowerPoint, leads
on PDF text, and is the fastest on every format.

## By format

| | Papyrus | MarkItDown | Docling |
|---|---:|---:|---:|
| **PDF** (7) text recall | **94%** | 90% | 86% |
| PDF heading recall | 78% | 0% | **100%** |
| PDF tables found (no automatic truth) | 87 | 149 ¹ | 84 |
| **Word** (9) text / headings / table cells | 100 / **100** / **100%** | 100 / 50 / 98% | 100 / **100** / 98% |
| **PowerPoint** (7) text / headings / cells | 97 / 100 / 96% | **100** / 100 / 96% | 96 / 100 / 96% (5 of 7 converted) |
| **Excel** (8) text / table cells | 84 / 82% | **91** / 96% | 90 / **98%** |
| **HTML** (2) text / headings / cells | 96 / 65 / 56% | **100** / **100** / 60% | 99 / 99 / **67%** |

¹ MarkItDown's 149 PDF "tables" are 134 from one paper (BERT), where it
turned two-column prose into pipe tables, plus 15 from the IRS form.

## Where Papyrus loses, and why

- **PDF headings (78% vs Docling's 100%).** Papyrus infers headings from
  the PDF outline and font sizes; deep outline levels in long papers
  (GPT-3: 50%) are missed. Docling's layout model finds them.
- **Excel (84% text, 82% cells).** Two causes. Papyrus prints the value a
  spreadsheet *displays* (5%), not the stored value (0.05), so the stored
  numbers in the truth don't all match — a deliberate choice that costs
  points here. And a one-cell sheet is written as a line of text, not a
  1×1 table, which scores 0% on `commentTest.xlsx` although the text is
  there; that one file is most of the cell gap.
- **HTML headings (65%).** Papyrus drops navigation chrome ("Table of
  Contents", "Previous topic", "Navigation"); the truth counts those
  headings. Every content heading is found.
- **The IRS 1040 form (71% text vs MarkItDown's 99%).** Form furniture
  inside table boxes is lost. Open.

## What the benchmark found in Papyrus — fixed before these numbers

The first run scored Papyrus **54%** text recall on the BERT paper. That
led to four real bugs, each fixed with a test that fails without the fix:

1. **Words ran together** ("Weintroduceanewlanguagemodel") on PDFs that
   set each space as its own span. BERT: 54% → 99% text recall.
2. **Two-column pages were read across, not down**, alternating between
   columns paragraph by paragraph. Pages are now read column by column,
   with tables slotted in reading order.
3. **Words hyphenated at a line end** stayed split ("representa- tion").
4. **Word text inside tracked insertions and content controls** was
   dropped.

Together: PDF text recall 79% → 94%; GPT-3 87% → 100%; FOMC 54% → 91%.

## Method

- **Corpus:** `bench/corpus.json` — arXiv papers (Attention, BERT, GPT-3),
  IRS forms and Publication 15, Federal Reserve projections, Apache POI's
  user-reported Word/PowerPoint/Excel files, Wikipedia and Python docs
  pages, a notebook, a large CSV. Two deliberately corrupt fuzzer files
  test robustness only: all three tools refuse them with an error.
- **Ground truth** (`bench/score.py`): Word heading styles and table cells
  (python-docx, merged cells counted once); PowerPoint slide titles and
  tables (python-pptx); every Excel cell (openpyxl, cached values); HTML
  `h1`–`h6` and `<td>/<th>`; for PDFs, text from `pdftotext` (Poppler,
  which none of the three tools use) and headings from the PDF's own
  bookmarks. PDF tables have no automatic truth and are reported as counts.
- **Metrics:** text recall = share of the reference's words present
  (multiset of lowercase alphanumeric tokens); heading recall = share of
  true headings present as Markdown headings; table cell recall = share of
  non-empty true cells present inside a Markdown table. YAML frontmatter
  and HTML comments are stripped from every output first, so no tool is
  credited for metadata.
- **Timing:** each tool is warmed up on a small file first (model loading
  is not counted), runs alone, with a 300 s limit per document.
- **Not converted:** Docling returned empty output for two PowerPoint
  files whose slides hold only images/SmartArt (Papyrus and MarkItDown
  returned the slide headings) and for an Excel file with no data, and
  does not accept Jupyter notebooks ("File format not allowed").

## Caveats

35 documents is a small corpus, chosen for variety, not size. The Excel and
Word files are Apache POI test cases — real user files, but skewed toward
edge cases. Docling ran with its default pipeline on CPU; a GPU would make
it much faster. Recall measures what survives, not reading order or
Markdown quality beyond headings and tables.

## Reproduce

```bash
python bench/fetch.py corpus/
python bench/convert_all.py papyrus corpus/ out/       # project venv
python bench/convert_all.py markitdown corpus/ out/    # venv with markitdown[all]
python bench/convert_all.py docling corpus/ out/       # venv with docling
python bench/score.py corpus/ out/ report.md
```

Full per-document results: [`results/report.md`](results/report.md),
raw scores: [`results/scores.json`](results/scores.json).
