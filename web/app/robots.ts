import type { MetadataRoute } from "next";

const BASE = (process.env.SITE_URL ?? "https://papyrus-web.vercel.app").replace(/\/$/, "");

export default function robots(): MetadataRoute.Robots {
  // Share pages carry other people's excerpts in their URLs; keep them out of search.
  return { rules: [{ userAgent: "*", allow: "/", disallow: ["/s/", "/api/"] }], sitemap: `${BASE}/sitemap.xml` };
}
