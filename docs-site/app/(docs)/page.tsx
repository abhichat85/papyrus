import type { Metadata } from "next";
import Link from "next/link";
import { getNav } from "@/lib/docs-nav";
import { HOME, locate } from "@/lib/nav";
import { SECTION_BLURBS, TRACE } from "@/lib/home-trace";
import { WEB_URL } from "@/lib/site";
import { SITE_NAME, openGraphFor } from "@/lib/og";
import { Icon } from "@/components/icons";
import { Outline } from "@/components/outline";
import { DocsFooter, PrevNext } from "@/components/page-parts";

export const metadata: Metadata = {
  title: { absolute: SITE_NAME },
  description: HOME.description,
  alternates: { canonical: "/" },
  openGraph: openGraphFor({ title: SITE_NAME, description: HOME.description, url: "/" }),
};

function slug(name: string) {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

/** The Introduction: the claim, a real run, then every page by section. */
export default function Home() {
  const nav = getNav();
  const sections = nav.flatMap((tab) => tab.sections.map((section) => ({ tab, section })));
  const has = (url: string) => locate(nav, url)?.item.isPage ?? false;
  const outline = [
    { id: "a-real-run", title: "A real run" },
    ...sections.map(({ section }) => ({ id: slug(section.name), title: section.name })),
  ];

  return (
    <div className="page-grid">
      <main id="main" className="sheet sheet--home" tabIndex={-1}>
        <span className="frame-mark frame-mark--tl" aria-hidden="true" />
        <span className="frame-mark frame-mark--tr" aria-hidden="true" />
        <header className="home-hero">
          <h1 className="display">
            Any file in,
            <span className="answer">agent-ready Markdown out.</span>
          </h1>
          <p className="lede">
            Papyrus turns PDF, Word, PowerPoint, Excel, HTML and more into clean, structured Markdown for agents,
            indexes and evals, with no LLM in the conversion path. Use it as a CLI, a Python library, an MCP server or
            an HTTP API.
          </p>
          <div className="home-actions">
            {has("/quickstart") && (
              <Link className="btn" href="/quickstart">
                <Icon name="rocket" />
                Quickstart
              </Link>
            )}
            {has("/in-plain-english") && (
              <Link className="btn btn--ghost" href="/in-plain-english">
                In plain English
              </Link>
            )}
          </div>
        </header>

        <section className="home-section" aria-labelledby="a-real-run">
          <h2 id="a-real-run">A real run</h2>
          <p className="section-lede">
            Papyrus Core {TRACE.version} on the{" "}
            <a href={`${WEB_URL}${TRACE.file.samplePath}`}>sample annual report</a> from the Papyrus site. Every line
            below is what that run reported.
          </p>
          <figure className="trace" aria-labelledby="trace-caption">
            <figcaption className="trace-bar" id="trace-caption">
              <span className="trace-prompt" aria-hidden="true">
                $
              </span>
              <code>{TRACE.command}</code>
            </figcaption>
            <div className="trace-body">
              <dl className="trace-steps">
                {TRACE.steps.map((row) => (
                  <div key={row.step} className="trace-row" data-structure={"structure" in row ? "" : undefined}>
                    <dt>{row.step}</dt>
                    <dd>
                      <span className="trace-value">{row.value}</span>
                      <span className="trace-note">{row.note}</span>
                    </dd>
                  </div>
                ))}
              </dl>
              <div className="trace-outline">
                <p className="trace-outline-head">Headings recovered</p>
                <ol>
                  {TRACE.headings.map((heading) => (
                    <li key={heading.text} style={{ paddingLeft: `${(heading.depth - 1) * 0.9}rem` }}>
                      <span aria-hidden="true">{"#".repeat(heading.depth)} </span>
                      {heading.text}
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          </figure>
        </section>

        {sections.map(({ section }) => {
          const items = section.items.filter((item) => item.url !== HOME.url);
          if (items.length === 0) return null;
          const id = slug(section.name);
          return (
            <section key={section.name} className="home-section" aria-labelledby={id}>
              <h2 id={id} className="index-head">
                <Icon name={section.icon} />
                {section.name}
              </h2>
              {SECTION_BLURBS[section.name] && <p className="section-lede">{SECTION_BLURBS[section.name]}</p>}
              <ul className="index-list">
                {items.map((item) => (
                  <li key={item.url}>
                    {item.isPage ? (
                      <Link href={item.url} className="index-link">
                        <span className="index-title">
                          {item.title}
                          <Icon name="arrow-right" />
                        </span>
                        {item.description && <span className="index-desc">{item.description}</span>}
                      </Link>
                    ) : (
                      <a href={item.url} className="index-link">
                        <span className="index-title">
                          {item.title}
                          <Icon name="arrow-up-right" />
                        </span>
                      </a>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          );
        })}

        <PrevNext nav={nav} url={HOME.url} />
        <DocsFooter />
      </main>
      <Outline items={outline} />
    </div>
  );
}
