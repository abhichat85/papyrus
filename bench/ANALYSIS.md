# What the benchmark says about Papyrus

_Summary refreshed against the current run (2026-12-07, GitHub Actions `ubuntu-latest`, CPU only: Papyrus 0.1.0, MarkItDown 0.1.9, Docling 2.156.0, Marker 2.2.1 fast and balanced, MinerU 4.3.0 basic). Papyrus is labelled 0.1.0 because that is what ran: the run is the 1.0 engine code at commit 909051b, before the version string is bumped to 1.0.0 for the release. Each tool ran in its own job on a machine GitHub assigned, and the CPUs differed (Papyrus's own job got an Intel Xeon 6975P-C; MarkItDown and Marker balanced an AMD EPYC 7763; Docling an EPYC 9V74; Marker fast and MinerU an EPYC 9V45). So every tool's job except Papyrus's own also converted the corpus with Papyrus on the same machine, after the tool, and RESULTS.md reports each tool's speed against Papyrus on that one CPU: the tool's median time over Papyrus's, both over the documents both converted. On the same machine every other tool is slower than Papyrus per document: MarkItDown 4.3×, Docling 7.1×, MinerU 7.9×, Marker fast 73× and Marker balanced 258×. The CPU matters: Papyrus took between 44 s and 81 s for the same 7 PDFs on the six machines, so absolute times across columns compare CPUs as well as tools. The sections below "Read it this way" are written by hand against the previous laptop run (2026-12-05, MarkItDown 0.1.5) and kept as history. The current numbers are in [`RESULTS.md`](RESULTS.md)._

## Read it this way

Papyrus has the fastest median time per document of every tool in the
benchmark (0.02 s; on the same machine, every other tool's median is 4.3× to 258× Papyrus's), and the best text recall (95%) of the tools that
converted every document. Marker balanced scores 97%, but only on the 20 of
35 documents it converted within the time limit, one of them a digital PDF.

- **MarkItDown is faster on PDFs** (30.3 s for all 7 PDFs against Papyrus's
  55.8 s, and 2.7× faster than Papyrus on the same machine) but drops PDF structure: 0% of PDF headings, and 71% of PDF text
  against Papyrus's 98%.
- **Docling has the best table-cell recall** (95% against 87%, on the 33
  documents it converted) and is about 7× slower than Papyrus per document on
  the same machine. On PDFs it is slower still: it hit the time limit on
  the 75-page GPT-3 paper, and the 6 PDFs it converted took 376 s against
  Papyrus's 35 s on the same machine (11×). It matches Papyrus on PDF
  headings (100% on those 6) and on Word.
- **Marker and MinerU are PDF-first** and do best on the scanned PDF
  (Marker 100%, MinerU 98% of a hand-transcribed passage), because OCR is on
  by default for them. Papyrus's OCR is opt-in, so out of the box it reads
  0% of the scan. They are also slow: Marker fast took 107 s for the 7 PDFs
  and MinerU 273 s.
- **Marker balanced needs a GPU.** Its Surya vision-language model, served by
  llama.cpp on the runner's 4 CPU cores, took 51 to 102 s per page on the
  two PDFs it finished: the one-page scan, read perfectly (100%, in 102 s),
  and the 5-page W-4 (99%, in 256 s). It hit the time limit on the other six
  digital PDFs, both HTML pages, the EPUB and two Office files. On a GPU it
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
