# What the benchmark says about Papyrus

_Summary refreshed against the current run (2026-12-06, GitHub Actions `ubuntu-latest`, CPU only: Papyrus 0.1.0, MarkItDown 0.1.9, Docling 2.156.0, Marker 2.2.1 fast and balanced, MinerU 4.3.0 basic). Papyrus is labelled 0.1.0 because that is what ran: the run is the 1.0 engine code at commit b92e326, before the version string is bumped to 1.0.0 for the release. Each tool ran in its own job on a machine GitHub assigned, and the CPUs differed (Papyrus's own job got an Intel Xeon 6975P-C; MarkItDown an AMD EPYC 7763; Docling and MinerU an EPYC 9V45; Marker fast an EPYC 9V74; Marker balanced a Xeon Platinum 8370C). So every tool's job except Papyrus's own also converted the corpus with Papyrus on the same machine, after the tool, and RESULTS.md reports each tool's speed against Papyrus on that one CPU: the tool's median time over Papyrus's, both over the documents both converted. On the same machine every other tool is slower than Papyrus per document: MarkItDown 4.4×, Docling 4.7×, MinerU 8.4×, Marker fast 85× and Marker balanced 177×. The CPU matters: Papyrus took between 40 s and 113 s for the same 7 PDFs on the five machines, so absolute times across columns compare CPUs as well as tools. The sections below "Read it this way" are written by hand against the previous laptop run (2026-12-05, MarkItDown 0.1.5) and kept as history. The current numbers are in [`RESULTS.md`](RESULTS.md)._

## Read it this way

Papyrus has the fastest median time per document of every tool in the
benchmark (0.02 s; on the same machine, every other tool's median is 4.4× to 177× Papyrus's), and the best text recall (95%) of the tools that
converted every document. Marker balanced scores 96%, but only on the 15 of
35 documents it finished within the time limit, none of them PDFs.

- **MarkItDown is faster on PDFs** (30.8 s for all 7 PDFs against Papyrus's
  56.9 s, and 2.6× faster than Papyrus on the same machine) but drops PDF structure: 0% of PDF headings, and 71% of PDF text
  against Papyrus's 97%.
- **Docling has the best table-cell recall** (95% against 87%, on the 34
  documents it converted) and is about
  8× slower than Papyrus on PDFs (451 s against 56.9 s; 11× on the same machine). It matches Papyrus
  on PDF headings (100%) and on Word.
- **Marker and MinerU are PDF-first** and do best on the scanned PDF
  (Marker 100%, MinerU 98% of a hand-transcribed passage), because OCR is on
  by default for them. Papyrus's OCR is opt-in, so out of the box it reads
  0% of the scan. They are also slow: Marker fast took 156 s for the 7 PDFs
  and MinerU 256 s.
- **Marker balanced needs a GPU.** Its Surya vision-language model, served by
  llama.cpp on the runner's 4 CPU cores, took about 185 s per page: it read
  the one-page scan perfectly (100%, in 185 s) but hit the time limit on
  every multi-page PDF, both HTML pages and several Office files. On a GPU it
  would be a different tool; this column shows it on a 4-core CPU like the rest.
- **Papyrus's gaps** are Excel (83% text, 82% cells against MarkItDown's 91%
  and 96%), HTML tables, and scans without opt-in OCR, explained below.

## Where Papyrus loses, and why (previous run)

- **Excel (84% text, 82% cells).** Two causes. Papyrus prints the value a
  spreadsheet *displays* (5%), not the stored value (0.05), so the stored
  numbers in the truth don't all match — a deliberate default, because a
  reader sees 5%; `spreadsheet_values="stored"` (CLI `--stored-values`)
  gives the raw values instead. And a one-cell sheet is written as a line
  of text, not a 1×1 table, which scores 0% on `commentTest.xlsx` although
  the text is there; that one file is most of the cell gap.
- **HTML headings (65%).** Papyrus drops navigation chrome ("Table of
  Contents", "Previous topic", "Navigation"); the truth counts those
  headings. Every content heading is found.
- **Dense forms.** The IRS 1040 is now at 94% text (MarkItDown 99%):
  the remaining loss is form labels set as tiny boxed characters.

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

A second round fixed the weak spots that run left open:

5. **PDF headings set across lines** — a section number on one line and
   its title on the next ("2.2" / "Training Dataset"), long titles
   wrapped, or a heading starting "2." read as a list item — are matched
   to the PDF's own bookmarks. PDF heading recall 78% → 100% (GPT-3 50% →
   100%, IRS Publication 15 84% → 100%).
6. **A form's layout grid detected as one page-sized table** (IRS 1040:
   86% of the page, cells keeping 55% of its words) dropped the rest of
   the page's text. Such a box is now read as text; a real table with
   awkward headers (FOMC, 25% of the page) stays a table. 1040: 71% → 94%.
7. **Word charts** are converted to tables of their data, in place, with
   date categories shown as dates.
8. **Excel cell comments** are kept, under their sheet.

PDF text recall 94% → 97%; overall heading recall 89% → 94%.
