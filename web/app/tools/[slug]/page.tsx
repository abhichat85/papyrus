import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import SiteNav from "@/components/SiteNav";
import { SponsorSlot } from "@/components/Sponsors";
import ToolHost from "@/components/tools/ToolHost";
import { CATEGORIES, TOOLS, findTool, toolHref } from "@/lib/tools";

type Params = { slug: string };

export function generateStaticParams(): Params[] {
  return TOOLS.filter((tool) => !tool.href).map((tool) => ({ slug: tool.slug }));
}

export const dynamicParams = false;

export async function generateMetadata({ params }: { params: Promise<Params> }): Promise<Metadata> {
  const tool = findTool((await params).slug);
  if (!tool) return {};
  return {
    title: `${tool.title} — free, in your browser | Papyrus`,
    description: `${tool.summary} Free, no sign-up, runs in your browser — nothing is uploaded.`,
    alternates: { canonical: `/tools/${tool.slug}` },
    openGraph: { title: `${tool.title} — free tool`, description: tool.summary, type: "website" },
  };
}

export default async function ToolPage({ params }: { params: Promise<Params> }) {
  const tool = findTool((await params).slug);
  if (!tool) notFound();
  const category = CATEGORIES.find((c) => c.key === tool.category);
  const related = TOOLS.filter((t) => t.category === tool.category && t.slug !== tool.slug).slice(0, 4);

  return (
    <>
      <SiteNav current="tools" />
      <main className="shell tool-page">
        <nav className="tool-crumbs" aria-label="Breadcrumb">
          <Link href="/tools">Free tools</Link>
          <span aria-hidden="true"> / </span>
          <span>{category?.title}</span>
        </nav>
        <header className="tool-head">
          <h1>{tool.title}</h1>
          <p className="lede">{tool.summary}</p>
          <span className="tool-badge">Runs in your browser · nothing is uploaded</span>
        </header>

        <ToolHost slug={tool.slug} />

        <SponsorSlot category={tool.category} />

        {related.length > 0 && (
          <aside className="tool-related" aria-labelledby="related">
            <h2 id="related">Related tools</h2>
            <ul className="tools-list tools-list--compact">
              {related.map((t) => (
                <li key={t.slug}>
                  <Link href={toolHref(t)} className="tool-card">
                    <span className="tool-card-title">{t.title}</span>
                    <span className="tool-card-summary">{t.summary}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </aside>
        )}
      </main>
      <footer>
        <div className="shell footer-inner">
          <span>
            <Link href="/tools">All free tools</Link> · <Link href="/">Papyrus converter</Link>
          </span>
          <span>
            Built by <a href="https://einsteinlabs.ai">Einstein Labs</a> · Apache-2.0
          </span>
        </div>
      </footer>
    </>
  );
}
