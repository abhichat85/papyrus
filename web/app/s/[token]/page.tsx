import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Ico from "@/components/Ico";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { RECOVERED_LABELS } from "@/lib/share";
import { tokenize } from "@/lib/markdown";
import { CONVERT_HREF, GITHUB } from "@/lib/site";
import { decodeToken, shareSecret } from "@/lib/server/share-token";

type Params = { params: Promise<{ token: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { token } = await params;
  const payload = decodeToken(token, shareSecret());
  // A shared card is someone's excerpt, not a page of the site: never indexed.
  if (!payload) return { title: "Page not found — Papyrus", robots: { index: false } };

  const title = `${payload.n} → Markdown`;
  return {
    title,
    description: payload.h,
    robots: { index: false },
    openGraph: { title, description: payload.h, type: "article" },
    twitter: { card: "summary_large_image", title, description: payload.h },
  };
}

export default async function SharedCard({ params }: Params) {
  const { token } = await params;
  const payload = decodeToken(token, shareSecret());
  if (!payload) notFound();

  const after = tokenize(payload.a.join("\n"));
  const stats = payload.r
    .map((value, index) => ({ value, label: RECOVERED_LABELS[index] }))
    .filter((stat) => stat.value > 0);

  return (
    <>
      <SiteNav />
      <main className="shell link-page share-page">
        <nav className="tool-crumbs" aria-label="Breadcrumb">
          <Link href={CONVERT_HREF}>Convert</Link>
          <span aria-hidden="true"> / </span>
          <span>Shared conversion</span>
        </nav>

        <header className="tool-head">
          <h1>{payload.t || payload.n}</h1>
          <p className="link-source">
            {payload.t ? `${payload.n} · ` : ""}
            {payload.f.toUpperCase()} · shared conversion
          </p>
          {payload.h && <p className="recovered-line">{payload.h}</p>}
          {stats.length > 0 && (
            <ul className="hero-note">
              {stats.map((stat) => (
                <li key={stat.label}>
                  {stat.value.toLocaleString()} {stat.label}
                </li>
              ))}
            </ul>
          )}
        </header>

        <div className="compare">
          <div className="compare-loss">
            <h3>
              <Ico name="flatText" />
              Text extraction
            </h3>
            <pre tabIndex={0} className="loss" aria-label="Plain text extraction excerpt">
              {payload.b.join("\n") || "(returned nothing)"}
            </pre>
          </div>
          <div className="compare-kept">
            <h3>
              <Ico name="structure" />
              Papyrus
            </h3>
            <pre tabIndex={0} aria-label="Papyrus Markdown excerpt">
              {after.map((line, index) => (
                <span key={index} className={line.kind}>
                  {line.text}
                  {"\n"}
                </span>
              ))}
            </pre>
          </div>
        </div>

        <div className="actions">
          <Link className="btn" href={CONVERT_HREF}>
            <Ico name="upload" />
            Convert your own file
          </Link>
          <a className="btn btn--ghost" href={GITHUB}>
            Get the source
          </a>
        </div>

        <p className="tool-footnote link-note">
          This excerpt travels inside the link itself — nothing was stored on a server. That is the same reason Papyrus
          runs on your own machine.
        </p>
      </main>
      <SiteFooter />
    </>
  );
}
