import { NextRequest } from "next/server";
import { convertLink } from "@/lib/server/convert-link";
import { linkFromPath } from "@/lib/server/link-fetch";

/**
 * Plain Markdown for scripts and agents. Reached by putting the site in
 * front of a link and adding ?format=md, or by asking for text/markdown
 * (next.config.mjs rewrites both here). Same safe fetch, same 24-hour
 * cache, and the response itself is cacheable at the edge.
 */
export const runtime = "nodejs";
export const maxDuration = 60;

const STATUS: Record<string, number> = { bad_link: 400, blocked: 403, too_large: 413, unsupported: 415, timeout: 504, too_many_redirects: 508 };

export async function GET(request: NextRequest, { params }: { params: Promise<{ link: string[] }> }) {
  const search = Object.fromEntries(request.nextUrl.searchParams.entries());
  const link = linkFromPath((await params).link, search);
  if (!link) {
    return new Response("Put a public link after the site's address, for example /https://arxiv.org/pdf/1706.03762?format=md\n", {
      status: 400,
      headers: { "content-type": "text/plain; charset=utf-8" },
    });
  }
  const client = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() || request.headers.get("x-real-ip");
  const outcome = await convertLink(link.toString(), client);
  if (!outcome.ok) {
    return new Response(`${outcome.message}\n`, {
      status: STATUS[outcome.code] ?? 502,
      headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" },
    });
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
