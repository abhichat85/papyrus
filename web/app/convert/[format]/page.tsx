import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Converter from "@/components/Converter";
import CopyButton from "@/components/CopyButton";
import Frame from "@/components/Frame";
import Ico, { type IconName } from "@/components/Ico";
import LinkForm from "@/components/LinkForm";
import { FormatSponsorSlot } from "@/components/Sponsors";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import examples from "@/content/format-examples.json";
import {
  FORMAT_PAGES,
  STATUS_LABEL,
  docsPage,
  exampleFor,
  exampleSampleFor,
  exampleTitleFor,
  familyNamed,
  familyOf,
  findFormatPage,
  formats,
  headingFor,
  hostedLimitsFor,
  limitFamiliesFor,
  localLimitsOf,
  presetFor,
  runStepsFor,
  type FormatPage,
} from "@/lib/format-pages";
import { INSTALL_OCR } from "@/lib/install";
import { tokenize } from "@/lib/markdown";
import { SITE_URL } from "@/lib/site";

type Params = { format: string };

export function generateStaticParams(): Params[] {
  return FORMAT_PAGES.map((page) => ({ format: page.slug }));
}

export const dynamicParams = false;

export async function generateMetadata({ params }: { params: Promise<Params> }): Promise<Metadata> {
  const page = findFormatPage((await params).format);
  if (!page) return {};
  return {
    title: page.title,
    description: page.description,
    alternates: { canonical: `/convert/${page.slug}` },
    openGraph: { title: headingFor(page), description: page.description, type: "website", url: `/convert/${page.slug}` },
  };
}

/** The opening line under each h1: what this format comes out as, in plain words. */
const INTRO: Record<string, string> = {
  pdf: "Drop a PDF and get Markdown with its headings, tables and columns in reading order, plus a page anchor for every page so an answer can cite it. Running headers and footers are removed.",
  word: "Drop a Word document and get Markdown that keeps its headings, nested lists and tables, merged cells included. Charts come through as tables, and tracked changes as accepted.",
  excel: "Drop a workbook and get one Markdown table per sheet, with displayed or stored values, merged cells and comments. Hidden sheets are skipped.",
  powerpoint: "Drop a deck and get Markdown with every slide in reading order, its tables, and the speaker notes under each slide.",
  html: "Drop a saved web page and get the article, not the page around it: navigation, headers, footers, scripts and forms are dropped, while headings, lists and tables stay.",
  website: "Paste a public link and get the page as Markdown: the article without the navigation, headers and footers around it. The link can point at a PDF or a Word file too.",
  csv: "Drop a CSV or TSV file and get a Markdown table with its header row, ready to paste into a prompt, a README or an issue.",
  json: "Drop a JSON or JSONL file and get Markdown a person or a model can read: uniform records become tables, and nested objects become headings and key/value lists.",
  epub: "Drop an EPUB and get the book as one Markdown file, chapter by chapter in reading order, with its headings and tables.",
  "chatgpt-claude":
    "ChatGPT and Claude read a Markdown table far better than a PDF's flattened text. Convert the file here, press “Copy for ChatGPT / Claude”, and paste the Markdown into the chat.",
};

const PAGE_ICON: Record<string, IconName> = {
  pdf: "pdf",
  word: "docx",
  excel: "xlsx",
  powerpoint: "pptx",
  html: "html",
  website: "link",
  csv: "csv",
  json: "json",
  epub: "epub",
  "chatgpt-claude": "agents",
};

function Heading({ page }: { page: FormatPage }) {
  if (page.slug === "chatgpt-claude") {
    return (
      <h1 className="display">
        Markdown for <span className="answer">ChatGPT and Claude</span>
      </h1>
    );
  }
  return (
    <h1 className="display">
      {page.name} <span className="answer">to Markdown</span>
    </h1>
  );
}

function MarkdownExcerpt({ text, label }: { text: string; label: string }) {
  return (
    <pre className="out" tabIndex={0} aria-label={label}>
      {tokenize(text).map((line, index) => (
        <span key={index} className={line.kind}>
          {line.text}
          {"\n"}
        </span>
      ))}
    </pre>
  );
}

export default async function FormatPageRoute({ params }: { params: Promise<Params> }) {
  const page = findFormatPage((await params).format);
  if (!page) notFound();

  const family = familyOf(page);
  const limitFamilies = limitFamiliesFor(page);
  const example = exampleFor(page, examples);
  const sampleName = exampleSampleFor(page);
  const scanned = familyNamed("PDF (scanned)");
  const steps = runStepsFor(page, SITE_URL);
  const others = FORMAT_PAGES.filter((other) => other.slug !== page.slug);

  return (
    <>
      <SiteNav current="convert" />
      <main className="format-page">
        <div className="shell">
          <header className="convert-head">
            <nav className="tool-crumbs" aria-label="Breadcrumb">
              <Link href="/formats">Formats</Link>
              <span aria-hidden="true"> / </span>
              <span>{page.name}</span>
            </nav>
            <Heading page={page} />
            <p className="lede">{INTRO[page.slug]}</p>
          </header>
        </div>

        <div className="shell format-app">
          {page.mode === "link" ? (
            <div className="format-link">
              <LinkForm />
              <p className="format-link-note">
                Or put the site&rsquo;s address in front of any public link:{" "}
                <code>{SITE_URL.replace(/^https?:\/\//, "")}/https://example.com/article</code>
              </p>
            </div>
          ) : (
            <div className="convert-app" id="convert">
              <Converter preset={presetFor(page)} entry={`format:${page.slug}`} />
            </div>
          )}

          <p className="convert-privacy">
            <Ico name="privacy" />
            <span>
              {page.mode === "link" ? (
                <>
                  Converting a public link caches the converted result for 24 hours, keyed by the link, so the next visit
                  is instant. Uploads are never stored, and no LLM reads the page.{" "}
                </>
              ) : (
                <>
                  Uploads are never stored: each file is converted in memory on the server and discarded. No LLM reads
                  your files.{" "}
                </>
              )}
              <Link href="/privacy">How Papyrus handles your files</Link>.
            </span>
          </p>
        </div>

        <FormatSponsorSlot slug={page.slug} />

        {example && (
          <Frame
            rail="Example"
            icon="compare"
            title={exampleTitleFor(page)}
            lede={
              <>
                The demo sample <code>{sampleName}</code>, converted by the same engine that runs above. On the left,
                what a plain text extraction returns; on the right, the first 30 lines of the Markdown Papyrus writes
                (its YAML header with the file&rsquo;s hash and conversion time is left out here).
              </>
            }
          >
            <div className="compare format-example">
              <div className="compare-loss">
                <h3 className="with-ico">
                  <Ico name="flatText" />
                  Plain text extraction
                </h3>
                <pre className="out loss" tabIndex={0} aria-label="Plain text extraction of the sample">
                  {example.before}
                </pre>
              </div>
              <div className="compare-kept">
                <h3 className="with-ico">
                  <Ico name="structure" />
                  Papyrus Markdown
                </h3>
                <MarkdownExcerpt text={example.after} label="Papyrus Markdown of the sample" />
              </div>
            </div>
          </Frame>
        )}

        <Frame
          rail="Keeps and limits"
          icon="coverage"
          title={page.slug === "chatgpt-claude" ? "What each format keeps, and where it stops." : "What it keeps, and where it stops."}
          lede={
            <>
              Straight from the support matrix the engine is tested against. Every format is on{" "}
              <Link href="/formats">the formats page</Link>.
            </>
          }
        >
          {page.slug === "chatgpt-claude" ? (
            <>
              <p className="format-hosted">
                <strong>On this site:</strong> {hostedLimitsFor(page)} The limits below are Papyrus Core&rsquo;s, on
                your own machine.
              </p>
              <div className="matrix-scroll" role="region" aria-label="Limits by format" tabIndex={0}>
                <table className="ledger format-ledger">
                  <thead>
                    <tr>
                      <th scope="col">Format</th>
                      <th scope="col">Keeps</th>
                      <th scope="col">Papyrus Core limits</th>
                    </tr>
                  </thead>
                  <tbody>
                    {limitFamilies.map((f) => (
                      <tr key={f.family}>
                        <th scope="row">{f.family}</th>
                        <td>{f.notes}</td>
                        <td>{localLimitsOf(f)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <table className="ledger format-facts">
              <tbody>
                <tr>
                  <th scope="row">
                    <span className="with-ico">
                      <Ico name="structure" />
                      Keeps
                    </span>
                  </th>
                  <td>{family.notes}</td>
                </tr>
                <tr>
                  <th scope="row">
                    <span className="with-ico">
                      <Ico name="size" />
                      Known limits
                    </span>
                  </th>
                  <td>
                    <span className="format-limit">
                      <strong>On this site:</strong> {hostedLimitsFor(page)}
                    </span>
                    <span className="format-limit">
                      <strong>Papyrus Core, on your machine:</strong> {localLimitsOf(family)}
                    </span>
                  </td>
                </tr>
                <tr>
                  <th scope="row">
                    <span className="with-ico">
                      <Ico name="formats" />
                      Extensions
                    </span>
                  </th>
                  <td className="format-exts">{family.extensions.join(" ")}</td>
                </tr>
                <tr>
                  <th scope="row">
                    <span className="with-ico">
                      <Ico name="status" />
                      Status
                    </span>
                  </th>
                  <td>
                    {STATUS_LABEL[family.status]}: {(formats.statuses as Record<string, string>)[family.status]}
                  </td>
                </tr>
              </tbody>
            </table>
          )}

          <div className="warn format-ocr">
            <strong className="warn-head">
              <Ico name="scan" />
              Digital documents only
            </strong>
            <p>
              Scanned pages and images have no text layer to read, and this site does not OCR them. {scanned.limits}{" "}
              Install Papyrus Core with that extra, then add <code>--ocr</code>:
            </p>
            <pre className="format-ocr-cmd" tabIndex={0} aria-label="Commands for local OCR">
              {`${INSTALL_OCR}\npapyrus convert FILE -o out/ --ocr`}
            </pre>
          </div>
        </Frame>

        <Frame
          rail="Run it yourself"
          icon="core"
          tone="sunk"
          title={page.mode === "link" ? "The same conversion from a terminal." : "The same conversion on your own machine."}
          lede={
            page.mode === "link"
              ? "Ask this site for plain Markdown with curl: the same safe fetch and the same 24-hour cache as the form above. Or download the page and convert the file with Papyrus Core, the open-source engine behind this site, on your own machine, with no LLM in the path."
              : "Papyrus Core is the open-source engine behind this page. Install it and the file never leaves your computer: the same bytes give the same Markdown, with no LLM in the path."
          }
        >
          <ol className="format-run">
            {steps.map((step) => (
              <li key={step.command}>
                <span className="format-run-label">{step.label}</span>
                <div className="install">
                  <code>{step.command}</code>
                  <CopyButton text={step.command} icon className="btn btn--ghost" />
                </div>
              </li>
            ))}
          </ol>
          <ul className="format-docs">
            <li>
              <a href={docsPage("quickstart", process.env.NEXT_PUBLIC_DOCS_URL)}>
                <Ico name="docs" />
                Quickstart
              </a>
            </li>
            <li>
              <a href={docsPage("cli", process.env.NEXT_PUBLIC_DOCS_URL)}>
                <Ico name="cli" />
                CLI reference
              </a>
            </li>
            <li>
              <a href={docsPage("output", process.env.NEXT_PUBLIC_DOCS_URL)}>
                <Ico name="chunks" />
                What the output holds
              </a>
            </li>
            <li>
              <a href={docsPage("formats", process.env.NEXT_PUBLIC_DOCS_URL)}>
                <Ico name="formats" />
                Supported formats in the docs
              </a>
            </li>
          </ul>
        </Frame>

        <nav className="shell format-others" aria-labelledby="other-formats">
          <h2 id="other-formats">Other conversions</h2>
          <ul>
            {others.map((other) => (
              <li key={other.slug}>
                <Link href={`/convert/${other.slug}`} className="with-ico">
                  <Ico name={PAGE_ICON[other.slug]} />
                  {headingFor(other)}
                </Link>
              </li>
            ))}
            <li>
              <Link href="/formats" className="with-ico">
                <Ico name="coverage" />
                Every format
              </Link>
            </li>
          </ul>
        </nav>
      </main>
      <SiteFooter />
    </>
  );
}
