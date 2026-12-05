# What the benchmark says about Papyrus

_Written by hand against the previous run (2026-12-05, an Apple-silicon laptop: Papyrus 0.1.0, MarkItDown 0.1.5, Docling 2.156.0) and refreshed with each benchmark; the current numbers are in [`RESULTS.md`](RESULTS.md)._

## Read it this way

Docling is the most thorough and by far the slowest on PDFs (17× Papyrus).
MarkItDown is fast and keeps the words but throws away structure — 0% of
PDF headings, and no PDF tables at all. Papyrus matches Docling on PDF
headings and on Word, leads on PDF text, and is the fastest on every
format. Its remaining gaps are Excel and HTML, explained below.

## Where Papyrus loses, and why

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
