import type { MetadataRoute } from "next";
import { source } from "@/lib/source";
import { SITE_URL } from "@/lib/site";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  // The home route (the Introduction) is built by the shell, not a docs file.
  return [{ url: `${SITE_URL}/` }, ...source.getPages().map((page) => ({ url: `${SITE_URL}${page.url}` }))];
}
