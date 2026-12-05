# Large-document profile

Timing and memory for converting long, digital, report-style PDFs
(`bench/make_long_pdf.py`: a heading, two paragraphs and an eight-row
ruled table per page). Reproduce with `python bench/profile_pdf.py`.

- **Date:** 2026-12-05
- **Machine:** Apple M1, macOS 15.5, Python 3.11
- **PyMuPDF:** 1.28.6
- **Method:** one conversion at a time, default `ConvertOptions`, each size in a
  fresh process. `seconds` is wall-clock for one `convert()` call. The
  tracemalloc peak comes from a second, separate conversion (tracemalloc slows
  it down, so it is never the timed run). Max RSS is the process high-water mark
  (`resource.getrusage`), which includes the interpreter and library imports
  (about 400 MB before any page is read) and PyMuPDF's native allocations,
  which tracemalloc cannot see.
- Single run per size, with other work on the machine, so treat ms/page as
  roughly 150 to 250 rather than as a precise figure. The 250-page row was
  slower per page than the 500-page row; that is run-to-run noise, not scaling.

## Local (this branch)

| pages | PDF MB | seconds | ms/page | tracemalloc peak MB | max RSS MB | words |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0.09 | 2.15 | 215 | 11.9 | 398 | 1805 |
| 50 | 0.44 | 8.87 | 177 | 12.7 | 416 | 8865 |
| 100 | 0.89 | 19.26 | 193 | 13.5 | 465 | 17691 |
| 250 | 2.24 | 63.60 | 254 | 16.1 | 423 | 44177 |
| 500 | 4.49 | 77.24 | 154 | 22.0 | 415 | 88311 |

No evidence of super-linear growth across these sizes (one run per size). Python-side
memory grows slowly, about 20 KB per page. RSS is dominated by the baseline.

## Deployed demo engine

`POST /v1/convert` with `response_format=markdown` against the Cloud Run demo
engine (the Cloud Run engine behind Papyrus Cloud), key sent in the
`x-papyrus-key` header from an environment variable.

- **Page limit:** the demo truncates above 40 pages, so only 10 and 40 pages
  were measured.
- This measures the **deployed build (current production), not this branch**.
- Seconds include upload, network, and any cold start, so the 10-page row
  (the first request) is inflated by it. The `billed pages` column is `?`
  because the deployed build does not return the `X-Papyrus-Pages` header.

| pages | PDF MB | seconds | ms/page | billed pages | words |
|---:|---:|---:|---:|---:|---:|
| 10 | 0.09 | 10.33 | 1033 | ? | 1805 |
| 40 | 0.36 | 22.09 | 552 | ? | 7099 |
