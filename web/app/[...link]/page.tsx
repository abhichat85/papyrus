import type { Metadata } from "next";
import { headers } from "next/headers";
import Link from "next/link";
import { notFound } from "next/navigation";
import LinkForm from "@/components/LinkForm";
import LinkResult from "@/components/LinkResult";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { estimateTokens } from "@/lib/text-tools";
import { convertLink, isPreviewBot } from "@/lib/server/convert-link";
import { isOwnFetcher, linkFromPath } from "@/lib/server/link-fetch";
import { TOO_MANY_FAILURES, countsAsFailure, failedLinks, visitorKey } from "@/lib/server/link-limits";

/**
 * The link trick: put the site's address in front of any public document
 * link, and this page fetches it safely, converts it, and shows the
 * result. Add ?format=md (or ask for text/markdown) for the bare Markdown.
 *
 * Status codes: a path that is not a link, a link whose document is not
 * there (404 or 410, or a host that does not resolve), and a nested fetch
 * by our own fetcher all call notFound(), so they answer 404. The App
 * Router gives a page no other way to set its status (only notFound(), and
 * redirects, change it), so the other failures — a refused, oversized or
 * unsupported link, a timeout, a rate limit — render their message with
 * 200. That page is noindex; scripts that need the exact status use the
 * ?format=md route, which answers each failure with its own code.
 */

type Props = {
  params: Promise<{ link: string[] }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export const maxDuration = 60;

function nameFromLink(url: URL): string {
  const last = url.pathname.split("/").filter(Boolean).pop();
  return last ? decodeURIComponent(last) : url.hostname;
}

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const url = linkFromPath((await params).link, await searchParams);
  if (!url) return { title: "Page not found — Papyrus", robots: { index: false } };
  const name = nameFromLink(url);
  // Never a conversion for metadata: a link preview stays cheap and generic.
  return {
    title: `${name} → AI-ready Markdown | Papyrus`,
    description: `${name} from ${url.hostname}, converted to clean Markdown with its tables and headings kept.`,
    robots: { index: false, follow: false },
    openGraph: { title: `${name} → AI-ready Markdown`, description: "Converted by Papyrus — free. Public links are cached for a day." },
  };
}

export default async function LinkPage({ params, searchParams }: Props) {
  const search = await searchParams;
  const url = linkFromPath((await params).link, search);
  if (!url) notFound();

  const request = await headers();
  // A link to the site itself, through an address the host check does not know.
  if (isOwnFetcher(request.get("user-agent"))) notFound();
  const name = nameFromLink(url);
  const link = url.toString();
  const raw = `/${link}${link.includes("?") ? "&" : "?"}format=md`;

  const frame = (body: React.ReactNode) => (
    <>
      <SiteNav />
      <main className="shell link-page">
        <nav className="tool-crumbs" aria-label="Breadcrumb">
          <Link href="/tools">Free tools</Link>
          <span aria-hidden="true"> / </span>
          <span>Convert a link</span>
        </nav>
        {body}
        <p className="tool-footnote link-note">
          Public documents are fetched by our server and the result is cached for 24 hours; uploaded files are never
          stored. Put <code>/</code> plus any link after this site&rsquo;s address, or add <code>?format=md</code> for
          plain Markdown.
        </p>
      </main>
    </>
  );

  if (isPreviewBot(request.get("user-agent"))) {
    return frame(
      <header className="tool-head">
        <h1>{name}</h1>
        <p className="lede">Open the link to convert this document to clean Markdown.</p>
      </header>,
    );
  }

  const visitor = visitorKey(request.get("x-forwarded-for"), request.get("x-real-ip"));
  const client = request.get("x-forwarded-for")?.split(",")[0]?.trim() || request.get("x-real-ip");
  const held = failedLinks.wait(visitor) > 0;
  const outcome = held ? ({ ok: false, code: "rate_limited", message: TOO_MANY_FAILURES } as const) : await convertLink(link, client);

  if (!outcome.ok) {
    if (!held && countsAsFailure(outcome.code)) failedLinks.record(visitor);
    if (outcome.code === "not_found") notFound();
    if (outcome.code === "starting") {
      return frame(
        <>
          <header className="tool-head">
            <h1>That link is not converted yet</h1>
            <p className="lede">{outcome.message}</p>
            <p className="link-source">
              <a href={`/${link}`}>Retry</a>
            </p>
          </header>
          <LinkForm initial={link} />
        </>,
      );
    }
    return frame(
      <>
        <header className="tool-head">
          <h1>That link could not be converted</h1>
          <p className="lede">{outcome.message}</p>
          <p className="link-source">
            <a href={link} rel="nofollow noopener" target="_blank">
              {link}
            </a>
          </p>
        </header>
        <LinkForm initial={link} />
      </>,
    );
  }

  const { result } = outcome;
  const host = new URL(result.finalUrl).hostname;
  return frame(
    <>
      <header className="tool-head">
        <h1>{result.title || result.filename}</h1>
        <p className="link-source">
          From{" "}
          <a href={result.finalUrl} rel="nofollow noopener" target="_blank">
            {host}
          </a>{" "}
          · {result.format.toUpperCase()} · {result.wordCount.toLocaleString()} words · ≈
          {estimateTokens(result.markdown).toLocaleString()} tokens
        </p>
        {result.headline && <p className="recovered-line">{result.headline}</p>}
      </header>
      <LinkResult
        markdown={result.markdown}
        baseline={result.baseline}
        filename={result.filename}
        format={result.format}
        rawHref={raw}
      />
      <LinkForm compact />
      <SiteFooter />
    </>,
  );
}
