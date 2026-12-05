import type { MetadataRoute } from "next";
import { SITE_URL as BASE } from "@/lib/site";

export default function robots(): MetadataRoute.Robots {
  // Share pages carry other people's excerpts in their URLs; keep them out of
  // search. The dashboard is behind sign-in and has nothing to index.
  return { rules: [{ userAgent: "*", allow: "/", disallow: ["/s/", "/api/", "/dashboard"] }], sitemap: `${BASE}/sitemap.xml` };
}
