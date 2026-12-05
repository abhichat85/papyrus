import type { Metadata } from "next";
import Link from "next/link";
import Frame from "@/components/Frame";
import Ico from "@/components/Ico";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import {
  FORMAT_PAGES,
  STATUS_LABEL,
  docsPage,
  formats,
  headingFor,
  hostedLimitForFamily,
  localLimitsOf,
  pagesForFamily,
} from "@/lib/format-pages";

export const metadata: Metadata = {
  title: "Supported formats: what Papyrus converts, keeps and refuses | Papyrus",
  description:
    "The full support matrix: every format Papyrus converts to Markdown, what each one keeps, its known limits, and what runs only locally with OCR. No LLM.",
  alternates: { canonical: "/formats" },
  openGraph: {
    title: "Supported formats — Papyrus",
    description: "Every format Papyrus converts to Markdown, what each keeps, and its known limits.",
    type: "website",
    url: "/formats",
  },
};

const STATUS_ORDER = ["supported", "local_only", "detected_only", "not_supported"] as const;

export default function FormatsPage() {
  const statuses = formats.statuses as Record<string, string>;
  return (
    <>
      <SiteNav />
      <main className="formats-page">
        <div className="shell">
          <header className="convert-head">
            <h1 className="display">
              Every format,
              <span className="answer">and where it stops.</span>
            </h1>
            <p className="lede">
              This is the matrix the engine is tested against, the same one behind the README and the docs. Digital
              documents convert on this site and on your own machine; scanned pages and images need OCR, which runs only
              locally.
            </p>
          </header>
        </div>

        <Frame
          rail="Support matrix"
          icon="coverage"
          title="What each format keeps."
          lede={
            <>
              Statuses are as the matrix writes them. Limits are shown twice: Papyrus Core&rsquo;s own, on your machine,
              and the smaller ones this site applies. Pick a format to try it in the converter, or read the same table in{" "}
              <a href={docsPage("formats", process.env.NEXT_PUBLIC_DOCS_URL)}>the docs</a>.
            </>
          }
        >
          <div className="matrix-scroll" role="region" aria-label="Support matrix" tabIndex={0}>
            <table className="matrix">
              <colgroup>
                <col className="matrix-col-format" />
                <col className="matrix-col-status" />
                <col />
                <col className="matrix-col-limits" />
                <col className="matrix-col-limits" />
                <col className="matrix-col-pages" />
              </colgroup>
              <thead>
                <tr>
                  <th scope="col">Format</th>
                  <th scope="col">Status</th>
                  <th scope="col">Keeps</th>
                  <th scope="col">Papyrus Core limits (your machine)</th>
                  <th scope="col">On this site</th>
                  <th scope="col">Try it</th>
                </tr>
              </thead>
              <tbody>
                {formats.families.map((family) => {
                  const pages = pagesForFamily(family.family);
                  return (
                    <tr key={family.family} data-status={family.status}>
                      <th scope="row">
                        {family.family}
                        <span className="matrix-exts">{family.extensions.join(" ")}</span>
                      </th>
                      <td className="matrix-status">{STATUS_LABEL[family.status]}</td>
                      <td>{family.notes}</td>
                      <td>{localLimitsOf(family) || "—"}</td>
                      <td>{hostedLimitForFamily(family) ?? "—"}</td>
                      <td>
                        {pages.length ? (
                          <ul className="matrix-pages">
                            {pages.map((page) => (
                              <li key={page.slug}>
                                <Link href={`/convert/${page.slug}`}>{headingFor(page)}</Link>
                              </li>
                            ))}
                          </ul>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Frame>

        <Frame rail="Statuses" icon="status" tone="sunk" title="What a status means.">
          <dl className="matrix-legend">
            {STATUS_ORDER.map((key) => (
              <div key={key}>
                <dt>{STATUS_LABEL[key]}</dt>
                <dd>{statuses[key]}</dd>
              </div>
            ))}
          </dl>
        </Frame>

        <nav className="shell format-others" aria-labelledby="format-pages">
          <h2 id="format-pages">Convert a format</h2>
          <ul>
            {FORMAT_PAGES.map((page) => (
              <li key={page.slug}>
                <Link href={`/convert/${page.slug}`} className="with-ico">
                  <Ico name="next" />
                  {headingFor(page)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </main>
      <SiteFooter />
    </>
  );
}
