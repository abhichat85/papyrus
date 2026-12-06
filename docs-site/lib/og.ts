import type { Metadata } from "next";
import { WEB_URL } from "./site";

/** The docs site's name in link previews. */
export const SITE_NAME = "Papyrus docs";

/**
 * Open Graph for a docs page: its own title and description, the site name,
 * and the Papyrus web site's preview card as the image (the docs have no
 * image of their own).
 */
export function openGraphFor(page: { title: string; description?: string; url: string }): NonNullable<Metadata["openGraph"]> {
  return {
    title: page.title,
    ...(page.description ? { description: page.description } : {}),
    url: page.url,
    siteName: SITE_NAME,
    type: "website",
    images: [{ url: `${WEB_URL}/opengraph-image`, width: 1200, height: 630, alt: "Papyrus — any file in, agent-ready Markdown out" }],
  };
}
