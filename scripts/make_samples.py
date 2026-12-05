"""Build the demo documents served by the landing page.

These are deliberately *realistic* rather than minimal: a multi-page PDF
with a real table and a running header, a Word document with nested lists,
a deck with speaker notes, and a workbook with number formats. The format
pages (/convert/[format]) add a web page with the furniture a real one has,
a CSV export, a JSON report and a small EPUB. The demo is only honest if the
samples exercise the parts of the engine the page claims work.

The text-based samples are written from strings in this file, and the EPUB
is zipped with the standard library at a fixed timestamp: no binary fixture
is committed, and the same script always writes the same bytes for them.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

# Write every output as `.save(OUT / "name.ext")`: scripts/deploy_site.sh parses that.
OUT = Path(__file__).resolve().parent.parent / "web" / "public" / "samples"

ROWS = [
    ["Metric", "FY 2023", "FY 2024", "FY 2025"],
    ["Revenue", "6,200,000", "10,040,000", "14,120,000"],
    ["Gross margin", "71%", "74%", "78%"],
    ["EBITDA", "310,000", "905,000", "2,140,000"],
    ["Net retention", "104%", "112%", "119%"],
    ["Headcount", "38", "61", "94"],
]

SUMMARY = [
    "Revenue grew forty one percent year over year, ahead of the conservative",
    "plan set at the start of the period. Growth came disproportionately from",
    "the enterprise segment, where net retention reached one hundred and",
    "nineteen percent on the back of two large expansions in the fourth",
    "quarter.",
]

OUTLOOK = [
    "The coming year compounds on this base. Three commitments shape the plan:",
    "hold gross margin above seventy five percent while absorbing the cost of",
    "the new region, keep headcount growth below revenue growth, and convert",
    "the pipeline built in the second half without discounting.",
]

RISKS = [
    "Concentration: the top ten accounts are thirty one percent of revenue.",
    "Currency: roughly a fifth of billings are non-dollar and unhedged.",
    "Hiring: two of the four regional leads are still open.",
]


def annual_report_pdf() -> None:
    import pymupdf

    doc = pymupdf.open()
    doc.set_metadata(
        {
            "title": "Annual Report 2025",
            "author": "Office of the CFO",
            "subject": "Audited results for the year ended 31 December 2025",
        }
    )

    def page_frame(page, number: int) -> None:
        # A running header and a page number on every page — exactly the
        # furniture Papyrus is supposed to notice and drop.
        page.insert_text((72, 46), "Annual Report 2025  |  Confidential", fontsize=8, color=(0.4, 0.4, 0.4))
        page.draw_line(pymupdf.Point(72, 54), pymupdf.Point(523, 54), color=(0.8, 0.8, 0.8), width=0.5)
        page.insert_text((295, 792), str(number), fontsize=8, color=(0.4, 0.4, 0.4))

    page = doc.new_page()
    page_frame(page, 1)
    page.insert_text((72, 120), "Annual Report", fontsize=30, fontname="hebo")
    page.insert_text((72, 152), "Financial year 2025", fontsize=14, color=(0.35, 0.35, 0.35))
    y = 210
    page.insert_text((72, y), "Executive Summary", fontsize=17, fontname="hebo")
    y += 28
    for line in SUMMARY:
        page.insert_text((72, y), line, fontsize=11)
        y += 17
    y += 18
    page.insert_text((72, y), "Highlights", fontsize=13, fontname="hebo")
    y += 24
    for bullet in (
        "- Enterprise pipeline doubled against the prior year",
        "- Gross churn fell to one point two percent",
        "- Two new regions opened, both ahead of schedule",
        "- First full year of positive operating cash flow",
    ):
        page.insert_text((80, y), bullet, fontsize=11)
        y += 17

    page = doc.new_page()
    page_frame(page, 2)
    y = 110
    page.insert_text((72, y), "Financial Performance", fontsize=17, fontname="hebo")
    y += 32
    left, widths, row_height = 72, [150, 100, 100, 100], 26
    for index, row in enumerate(ROWS):
        x = left
        top = y + index * row_height
        for width, cell in zip(widths, row, strict=False):
            rect = pymupdf.Rect(x, top, x + width, top + row_height)
            page.draw_rect(rect, color=(0.75, 0.75, 0.75), width=0.6)
            page.insert_text(
                (x + 8, top + 17),
                cell,
                fontsize=10,
                fontname="hebo" if index == 0 else "helv",
            )
            x += width
    y += len(ROWS) * row_height + 34
    page.insert_text((72, y), "Risks", fontsize=13, fontname="hebo")
    y += 24
    for risk in RISKS:
        page.insert_text((80, y), f"- {risk}", fontsize=11)
        y += 17

    page = doc.new_page()
    page_frame(page, 3)
    y = 110
    page.insert_text((72, y), "Outlook", fontsize=17, fontname="hebo")
    y += 28
    for line in OUTLOOK:
        page.insert_text((72, y), line, fontsize=11)
        y += 17

    doc.save(OUT / "annual-report.pdf")
    doc.close()


def quarterly_review_docx() -> None:
    import docx

    d = docx.Document()
    d.core_properties.title = "Quarterly Business Review - Q4 2025"
    d.core_properties.author = "Office of the CFO"

    d.add_heading("Quarterly Business Review", 0)
    d.add_paragraph("Q4 2025 - prepared for the board", style="Subtitle")

    d.add_heading("Executive summary", 1)
    para = d.add_paragraph("The quarter closed at ")
    para.add_run("$4.1M").bold = True
    para.add_run(" in revenue, ")
    para.add_run("18% ahead").bold = True
    para.add_run(" of plan. The beat was concentrated in enterprise, where two expansions closed early. ")
    para.add_run("Margin held").italic = True
    para.add_run(" despite the cost of the new region.")

    d.add_heading("What drove it", 2)
    for text, style in (
        ("Enterprise expansions", "List Bullet"),
        ("Two accounts moved from team to enterprise tier", "List Bullet 2"),
        ("Neither required a discount", "List Bullet 2"),
        ("Lower churn", "List Bullet"),
        ("Gross churn at 1.2%, down from 2.1%", "List Bullet 2"),
        ("Self-serve conversion", "List Bullet"),
    ):
        try:
            d.add_paragraph(text, style=style)
        except KeyError:
            d.add_paragraph(text, style="List Bullet")

    d.add_heading("The numbers", 2)
    table = d.add_table(rows=len(ROWS), cols=4)
    table.style = "Table Grid"
    for r, row in enumerate(ROWS):
        for c, value in enumerate(row):
            table.cell(r, c).text = value

    d.add_heading("Decisions needed", 1)
    for item in (
        "Approve the second engineering pod for the platform team.",
        "Sign off on hedging roughly a fifth of non-dollar billings.",
        "Confirm the pricing change lands before the renewal cohort in March.",
    ):
        d.add_paragraph(item, style="List Number")

    d.add_paragraph("Prepared by the office of the CFO. Figures are unaudited.")
    d.save(OUT / "quarterly-review.docx")


def launch_deck_pptx() -> None:
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    prs.core_properties.title = "Papyrus - launch review"

    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "Papyrus"
    slide.placeholders[1].text = "Universal document ingestion for agents"
    slide.notes_slide.notes_text_frame.text = (
        "Open with the retrieval failure story - the table that became prose."
    )

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "The problem"
    frame = slide.placeholders[1].text_frame
    frame.text = "Models read text. Knowledge lives in files."
    for text, level in (
        ("Text extraction keeps the words", 1),
        ("and throws away the structure", 1),
        ("A flattened table cannot answer a question about the table", 2),
        ("Retrieval quality is capped by ingestion quality", 0),
    ):
        para = frame.add_paragraph()
        para.text = text
        para.level = level
    slide.notes_slide.notes_text_frame.text = "Don't rush this slide. It is the whole pitch."

    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = "Where we are"
    shape = slide.shapes.add_table(5, 3, Inches(0.7), Inches(1.8), Inches(8.6), Inches(3))
    cells = [
        ["Area", "Status", "Note"],
        ["Formats", "22", "PDF through ZIP"],
        ["Tests", "180", "79% coverage"],
        ["Median latency", "180 ms", "48-page PDF"],
        ["LLM calls", "0", "By design"],
    ]
    for r, row in enumerate(cells):
        for c, value in enumerate(row):
            shape.table.cell(r, c).text = value

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "What ships next"
    frame = slide.placeholders[1].text_frame
    frame.text = "OCR for scanned archives"
    for text in ("Layout-aware column detection", "Optional local model for cleanup", "Kubernetes chart"):
        para = frame.add_paragraph()
        para.text = text

    prs.save(OUT / "launch-deck.pptx")


def revenue_model_xlsx() -> None:
    import openpyxl
    from openpyxl.styles import Font

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Revenue"
    ws.append(["Month", "New", "Expansion", "Churn", "Net", "Growth"])
    for cell in ws[1]:
        cell.font = Font(bold=True)

    rows = [
        ("2025-01", 310000, 74000, -22000, 362000, 0.051),
        ("2025-02", 344000, 91000, -18000, 417000, 0.152),
        ("2025-03", 401000, 88000, -25000, 464000, 0.113),
        ("2025-04", 388000, 132000, -19000, 501000, 0.080),
        ("2025-05", 452000, 121000, -31000, 542000, 0.082),
        ("2025-06", 498000, 165000, -27000, 636000, 0.173),
    ]
    for row in rows:
        ws.append(list(row))
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=5):
        for cell in row:
            cell.number_format = '"$"#,##0'
    for row in ws.iter_rows(min_row=2, min_col=6, max_col=6):
        row[0].number_format = "0.0%"
    ws.append([])
    ws.append(["Unaudited management figures."])

    costs = wb.create_sheet("Costs")
    costs.append(["Category", "Monthly", "Share"])
    for cell in costs[1]:
        cell.font = Font(bold=True)
    for row in (
        ("Salaries", 412000, 0.68),
        ("Infrastructure", 61000, 0.10),
        ("Marketing", 88000, 0.15),
        ("Other", 42000, 0.07),
    ):
        costs.append(list(row))
    for row in costs.iter_rows(min_row=2, min_col=2, max_col=2):
        row[0].number_format = '"$"#,##0'
    for row in costs.iter_rows(min_row=2, min_col=3, max_col=3):
        row[0].number_format = "0%"

    scratch = wb.create_sheet("Scratch")
    scratch.append(["working notes", "do not circulate"])
    scratch.sheet_state = "hidden"

    wb.save(OUT / "revenue-model.xlsx")


class _Text:
    """A text sample with the same `.save(path)` the office libraries give their documents."""

    def __init__(self, text: str) -> None:
        self.text = text

    def save(self, path: Path) -> None:
        path.write_bytes(self.text.encode("utf-8"))


EXPENSE_POLICY_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Travel and expense policy | Northwind Handbook</title>
  <meta name="description" content="What the company pays for when you travel, and how to claim it.">
  <style>body { font-family: Georgia, serif; max-width: 42rem; margin: auto; }</style>
  <script>window.dataLayer = window.dataLayer || [];</script>
</head>
<body>
  <header class="site-header">
    <a href="/">Northwind Handbook</a>
    <nav aria-label="Main">
      <ul>
        <li><a href="/people">People</a></li>
        <li><a href="/finance">Finance</a></li>
        <li><a href="/it">IT</a></li>
        <li><a href="/search">Search</a></li>
      </ul>
    </nav>
  </header>
  <main>
    <article>
      <h1>Travel and expense policy</h1>
      <p>Last reviewed in January 2026 by the finance team. This policy covers anyone who travels or spends money on the company&rsquo;s behalf, including contractors on a monthly retainer.</p>

      <h2>Before you book</h2>
      <p>Book through the travel portal whenever you can. It applies the negotiated rates, keeps an itinerary we can reach you on, and sends the receipt to finance for you.</p>
      <ul>
        <li>Flights under six hours are economy; longer flights may be premium economy.</li>
        <li>Trains are preferred to flights for any journey under four hours.</li>
        <li>Book at least fourteen days ahead unless the trip was not known in time.</li>
      </ul>

      <h2>Daily limits</h2>
      <p>The limits below include tax and tips. Anything above them needs your manager&rsquo;s written approval before the trip, not after it.</p>
      <table>
        <thead>
          <tr><th>Category</th><th>Standard city</th><th>High-cost city</th><th>Receipt needed</th></tr>
        </thead>
        <tbody>
          <tr><td>Hotel, per night</td><td>$180</td><td>$290</td><td>Always</td></tr>
          <tr><td>Meals, per day</td><td>$65</td><td>$90</td><td>Over $25</td></tr>
          <tr><td>Ground transport, per day</td><td>$45</td><td>$70</td><td>Over $25</td></tr>
          <tr><td>Client dinner, per guest</td><td>$95</td><td>$140</td><td>Always</td></tr>
        </tbody>
      </table>

      <h2>Claiming it back</h2>
      <ol>
        <li>Photograph each receipt on the day you get it.</li>
        <li>Submit the claim within thirty days of the trip ending.</li>
        <li>Your manager approves it; finance pays it in the next payroll run.</li>
      </ol>

      <h3>What we never pay for</h3>
      <p>Upgrades you chose for yourself, minibar charges, traffic and parking fines, and <strong>any expense without a receipt over $25</strong>.</p>

      <blockquote>When in doubt, ask before you spend. A two-line message saves a rejected claim.</blockquote>
    </article>
  </main>
  <aside class="newsletter">
    <form action="/subscribe" method="post">
      <label>Get handbook updates <input type="email" name="email"></label>
      <button type="submit">Subscribe</button>
    </form>
  </aside>
  <footer class="site-footer">
    <p>&copy; 2026 Northwind Ltd. Internal use only.</p>
    <nav aria-label="Footer"><a href="/privacy">Privacy</a> <a href="/contact">Contact</a></nav>
  </footer>
  <script src="/analytics.js"></script>
</body>
</html>
"""

REGIONS_CSV = """month,region,new_customers,revenue_usd,churned_usd,net_revenue_usd
2025-07,North America,42,612000,-18000,594000
2025-07,Europe,27,341000,-12500,328500
2025-07,Asia Pacific,15,166000,-4100,161900
2025-08,North America,39,598000,-21000,577000
2025-08,Europe,31,372500,-9800,362700
2025-08,Asia Pacific,18,189000,-6300,182700
2025-09,North America,47,655000,-16400,638600
2025-09,Europe,29,360200,-14100,346100
2025-09,Asia Pacific,21,214800,-5200,209600
2025-10,North America,51,702300,-19900,682400
2025-10,Europe,34,398700,-11000,387700
2025-10,Asia Pacific,24,236100,-7400,228700
"""

SERVICE_REPORT = {
    "report": "Platform status, November 2025",
    "generated": "2025-12-01",
    "owner": {"team": "Platform reliability", "on_call": "rotation B", "contact": "#platform-status"},
    "summary": {
        "availability": "99.97%",
        "incidents": 2,
        "median_latency_ms": 184,
        "error_budget_left": "71%",
    },
    "services": [
        {"name": "api-gateway", "region": "eu-west", "uptime": "99.99%", "p95_ms": 212, "deploys": 18},
        {"name": "auth", "region": "eu-west", "uptime": "99.98%", "p95_ms": 96, "deploys": 6},
        {"name": "billing", "region": "us-east", "uptime": "99.95%", "p95_ms": 341, "deploys": 4},
        {"name": "search", "region": "us-east", "uptime": "99.93%", "p95_ms": 288, "deploys": 11},
        {"name": "notifications", "region": "ap-south", "uptime": "99.99%", "p95_ms": 130, "deploys": 9},
    ],
    "incidents": [
        {
            "id": "INC-2041",
            "date": "2025-11-06",
            "service": "billing",
            "minutes": 23,
            "cause": "A certificate expired on the payment provider's callback endpoint.",
        },
        {
            "id": "INC-2057",
            "date": "2025-11-19",
            "service": "search",
            "minutes": 41,
            "cause": "An index rebuild ran during peak hours and starved the query nodes.",
        },
    ],
}

BOOK_TITLE = "The Ledger Keeper's Handbook"
BOOK_CHAPTERS = [
    (
        "chapter-1.xhtml",
        """<h1>Chapter 1. Why the ledger matters</h1>
<p>Every company keeps two stories about itself. One is told in meetings and decks. The other is written in the ledger, a line at a time, and it is the only one an auditor will believe.</p>
<p>A good ledger keeper does three things well:</p>
<ul>
  <li>Records each transaction on the day it happens.</li>
  <li>Never edits a closed period; corrections are new entries.</li>
  <li>Can explain any balance from its entries alone.</li>
</ul>
<h2>The cost of a late entry</h2>
<p>An entry made a month late is not just late. It is made from memory, and memory rounds. Small roundings compound into reconciliations that take a week instead of an afternoon.</p>""",
    ),
    (
        "chapter-2.xhtml",
        """<h1>Chapter 2. Closing the month</h1>
<p>The close is a checklist, not a ritual. Run it in the same order every month and the surprises move from the last day to the first.</p>
<table>
  <thead><tr><th>Day</th><th>Step</th><th>Owner</th></tr></thead>
  <tbody>
    <tr><td>1</td><td>Bank reconciliations</td><td>Treasury</td></tr>
    <tr><td>2</td><td>Accruals and prepayments</td><td>Accounting</td></tr>
    <tr><td>3</td><td>Revenue cut-off review</td><td>Revenue team</td></tr>
    <tr><td>4</td><td>Management accounts issued</td><td>Controller</td></tr>
  </tbody>
</table>
<h2>When the numbers disagree</h2>
<p>Start from the bank. Cash is the one figure someone outside the company has already checked; every other balance is reconciled back to it.</p>""",
    ),
    (
        "chapter-3.xhtml",
        """<h1>Chapter 3. Keeping the trail</h1>
<p>An auditor asks one question in many forms: <em>show me where this number came from</em>. The answer is a trail, from the report to the entry to the document behind it.</p>
<ol>
  <li>Attach the source document to every entry over the review threshold.</li>
  <li>Name files by date, counterparty and amount.</li>
  <li>Keep them for the statutory period, then a year more.</li>
</ol>""",
    ),
]

_EPOCH = (2025, 1, 1, 0, 0, 0)


class _Epub:
    """A small EPUB 3 book, zipped with the standard library at a fixed timestamp."""

    def __init__(self, title: str, author: str, chapters: list[tuple[str, str]]) -> None:
        self.title = title
        self.author = author
        self.chapters = chapters

    def _files(self) -> list[tuple[str, str]]:
        items = "\n".join(
            f'    <item id="c{i}" href="{name}" media-type="application/xhtml+xml"/>'
            for i, (name, _) in enumerate(self.chapters, 1)
        )
        spine = "\n".join(f'    <itemref idref="c{i}"/>' for i in range(1, len(self.chapters) + 1))
        nav_items = "\n".join(
            f'      <li><a href="{name}">{body.split("</h1>")[0].removeprefix("<h1>")}</a></li>'
            for name, body in self.chapters
        )
        opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="book-id">urn:uuid:5f0c1a52-8f1e-4c1e-9a43-2d6f1b7c9e10</dc:identifier>
    <dc:title>{self.title.replace("'", "&#8217;")}</dc:title>
    <dc:creator>{self.author}</dc:creator>
    <dc:language>en</dc:language>
    <meta property="dcterms:modified">2025-01-01T00:00:00Z</meta>
  </metadata>
  <manifest>
    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
{items}
  </manifest>
  <spine>
{spine}
  </spine>
</package>
"""
        container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
"""
        nav = f"""<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Contents</title></head>
<body>
  <nav epub:type="toc"><h1>Contents</h1>
    <ol>
{nav_items}
    </ol>
  </nav>
</body>
</html>
"""
        files = [
            ("META-INF/container.xml", container),
            ("OEBPS/content.opf", opf),
            ("OEBPS/nav.xhtml", nav),
        ]
        for name, body in self.chapters:
            files.append(
                (
                    f"OEBPS/{name}",
                    '<?xml version="1.0" encoding="utf-8"?>\n'
                    '<html xmlns="http://www.w3.org/1999/xhtml">\n'
                    f"<head><title>{self.title}</title></head>\n<body>\n{body}\n</body>\n</html>\n",
                )
            )
        return files

    def save(self, path: Path) -> None:
        with zipfile.ZipFile(path, "w") as book:
            # The mimetype comes first and uncompressed, as the EPUB container spec requires.
            book.writestr(zipfile.ZipInfo("mimetype", _EPOCH), "application/epub+zip", zipfile.ZIP_STORED)
            for name, text in self._files():
                book.writestr(zipfile.ZipInfo(name, _EPOCH), text.encode("utf-8"), zipfile.ZIP_DEFLATED)


def text_samples() -> None:
    page = _Text(EXPENSE_POLICY_HTML)
    page.save(OUT / "sample.html")

    table = _Text(REGIONS_CSV)
    table.save(OUT / "sample.csv")

    report = _Text(json.dumps(SERVICE_REPORT, indent=2) + "\n")
    report.save(OUT / "sample.json")


def handbook_epub() -> None:
    book = _Epub(BOOK_TITLE, "Office of the CFO", BOOK_CHAPTERS)
    book.save(OUT / "sample.epub")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    annual_report_pdf()
    quarterly_review_docx()
    launch_deck_pptx()
    revenue_model_xlsx()
    text_samples()
    handbook_epub()
    for path in sorted(OUT.iterdir()):
        print(f"  {path.name:26} {path.stat().st_size:>8,} bytes")


if __name__ == "__main__":
    main()
