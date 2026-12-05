import type { MetadataRoute } from "next";
import { SITE_URL as BASE } from "@/lib/site";
import { FORMAT_PAGES } from "@/lib/format-pages";
import { TOOLS } from "@/lib/tools";

// Papyrus Dev's /signin and /dashboard are left out on purpose: one is a
// form, the other is behind sign-in, and neither has anything to index.
// e2e/pages.ts reads this list, so they get their own checks in signin.spec.ts.
export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: `${BASE}/`, changeFrequency: "weekly", priority: 1 },
    { url: `${BASE}/convert`, changeFrequency: "monthly", priority: 0.9 },
    ...FORMAT_PAGES.map((page) => ({
      url: `${BASE}/convert/${page.slug}`,
      changeFrequency: "monthly" as const,
      priority: 0.8,
    })),
    { url: `${BASE}/formats`, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE}/core`, changeFrequency: "monthly", priority: 0.8 },
    { url: `${BASE}/cloud`, changeFrequency: "monthly", priority: 0.8 },
    { url: `${BASE}/dev`, changeFrequency: "monthly", priority: 0.8 },
    { url: `${BASE}/pricing`, changeFrequency: "monthly", priority: 0.8 },
    { url: `${BASE}/tools`, changeFrequency: "weekly", priority: 0.9 },
    { url: `${BASE}/sponsor`, changeFrequency: "monthly", priority: 0.4 },
    { url: `${BASE}/benchmark`, changeFrequency: "monthly", priority: 0.6 },
    { url: `${BASE}/changelog`, changeFrequency: "weekly", priority: 0.5 },
    { url: `${BASE}/security`, changeFrequency: "monthly", priority: 0.5 },
    { url: `${BASE}/privacy`, changeFrequency: "yearly", priority: 0.3 },
    { url: `${BASE}/terms`, changeFrequency: "yearly", priority: 0.3 },
    ...TOOLS.filter((tool) => !tool.href).map((tool) => ({
      url: `${BASE}/tools/${tool.slug}`,
      changeFrequency: "monthly" as const,
      priority: 0.7,
    })),
  ];
}
