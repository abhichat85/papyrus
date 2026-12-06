import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { source } from "@/lib/source";
import { getNav } from "@/lib/docs-nav";
import { viewedPage } from "@/lib/analytics";
import { DocsViewTracker } from "@/lib/view-tracker";
import { SITE_URL } from "@/lib/site";
import { SITE_NAME, openGraphFor } from "@/lib/og";
import { Outline } from "@/components/outline";
import { PageActions } from "@/components/page-actions";
import { Breadcrumbs, DocsFooter, PrevNext, mdxComponents } from "@/components/page-parts";

type Props = { params: Promise<{ slug: string[] }> };

export default async function Page({ params }: Props) {
  const { slug } = await params;
  const page = source.getPage(slug);
  if (!page) notFound();

  const nav = getNav();
  const MDX = page.data.body;
  const viewed = viewedPage(source, slug);
  const markdownPath = `${page.url}.md`;
  const outline = page.data.toc
    .filter((item) => item.depth === 2)
    .map((item) => ({ id: item.url.replace(/^#/, ""), title: item.title }));

  return (
    <div className="page-grid">
      <main id="main" className="sheet" tabIndex={-1}>
        <span className="frame-mark frame-mark--tl" aria-hidden="true" />
        <span className="frame-mark frame-mark--tr" aria-hidden="true" />
        <article>
          <header className="page-head">
            <Breadcrumbs nav={nav} url={page.url} />
            <h1 className="page-title">{page.data.title}</h1>
            {page.data.description && <p className="page-desc">{page.data.description}</p>}
            <PageActions markdownPath={markdownPath} absoluteMarkdownUrl={`${SITE_URL}${markdownPath}`} />
          </header>
          {viewed && <DocsViewTracker page={viewed} />}
          <div className="prose">
            <MDX components={mdxComponents(nav)} />
          </div>
        </article>
        <PrevNext nav={nav} url={page.url} />
        <DocsFooter />
      </main>
      <Outline items={outline} />
    </div>
  );
}

export function generateStaticParams() {
  return source.generateParams().filter((params) => params.slug.length > 0);
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const page = source.getPage(slug);
  if (!page) notFound();
  return {
    title: page.data.title,
    description: page.data.description,
    alternates: { canonical: page.url },
    openGraph: openGraphFor({
      title: page.data.title ? `${page.data.title} · ${SITE_NAME}` : SITE_NAME,
      description: page.data.description,
      url: page.url,
    }),
  };
}
