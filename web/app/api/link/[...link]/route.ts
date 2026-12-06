import { NextRequest } from "next/server";
import { convertLink } from "@/lib/server/convert-link";
import { isOwnFetcher, linkFromPath } from "@/lib/server/link-fetch";
import { TOO_MANY_FAILURES, countsAsFailure, failedLinks, linkStatus, visitorKey } from "@/lib/server/link-limits";

/**
 * Plain Markdown for scripts and agents. Reached by putting the site in
 * front of a link and adding ?format=md, or by asking for text/markdown
 * (next.config.ts rewrites both here). Same safe fetch, same 24-hour
 * cache, and the response itself is cacheable at the edge. A failure
 * answers with its own status (lib/server/link-limits.ts), with
 * Retry-After when the visitor should wait.
 */
export const runtime = "nodejs";
export const maxDuration = 60;

const text = (body: string, status: number, headers: Record<string, string> = {}) =>
  new Response(`${body}\n`, {
    status,
    headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store", ...headers },
  });

export async function GET(request: NextRequest, { params }: { params: Promise<{ link: string[] }> }) {
  // A link to the site itself, reached through an address the host check
  // does not know: refuse rather than fetch ourselves again.
  if (isOwnFetcher(request.headers.get("user-agent"))) return text("Papyrus does not fetch its own pages.", 403);

  const search = Object.fromEntries(request.nextUrl.searchParams.entries());
  const link = linkFromPath((await params).link, search);
  if (!link) return text("Put a public link after the site's address, for example /https://arxiv.org/pdf/1706.03762?format=md", 400);

  const forwarded = request.headers.get("x-forwarded-for");
  const realIp = request.headers.get("x-real-ip");
  const visitor = visitorKey(forwarded, realIp);
  const wait = failedLinks.wait(visitor);
  if (wait) return text(TOO_MANY_FAILURES, 429, { "retry-after": String(wait) });

  const client = forwarded?.split(",")[0]?.trim() || realIp;
  const outcome = await convertLink(link.toString(), client);
  if (!outcome.ok) {
    if (countsAsFailure(outcome.code)) failedLinks.record(visitor);
    return text(outcome.message, linkStatus(outcome.code), outcome.retryAfter ? { "retry-after": String(outcome.retryAfter) } : {});
  }
  return new Response(outcome.result.markdown, {
    headers: {
      "content-type": "text/markdown; charset=utf-8",
      "cache-control": "public, s-maxage=86400, stale-while-revalidate=3600",
      "x-robots-tag": "noindex",
      "x-papyrus-source": outcome.result.finalUrl,
    },
  });
}
