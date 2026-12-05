import type { MetadataRoute } from "next";
import { TOOLS } from "@/lib/tools";

// Set SITE_URL once a custom domain is live.
const BASE = (process.env.SITE_URL ?? "https://papyrus-web.vercel.app").replace(/\/$/, "");

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: `${BASE}/`, changeFrequency: "weekly", priority: 1 },
    { url: `${BASE}/convert`, changeFrequency: "monthly", priority: 0.9 },
    { url: `${BASE}/tools`, changeFrequency: "weekly", priority: 0.9 },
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
