import { FORMAT_PAGES, familyOf, findFormatPage } from "@/lib/format-pages";
import { OG_SIZE, ogCard } from "@/lib/og-card";

/** Each format page's link preview: the conversion it does. Static per format; nothing from a visitor goes in. */

export const runtime = "nodejs";
export const alt = "Papyrus — this format converted to clean Markdown";
export const size = OG_SIZE;
export const contentType = "image/png";

export function generateStaticParams() {
  return FORMAT_PAGES.map((page) => ({ format: page.slug }));
}

export default async function Image({ params }: { params: Promise<{ format: string }> }) {
  const page = findFormatPage((await params).format) ?? FORMAT_PAGES[0];
  if (page.slug === "chatgpt-claude") {
    return ogCard({ first: "Markdown for", second: "ChatGPT and Claude", chips: page.extensions });
  }
  const chips = page.mode === "link" ? ["any public link", ".html", ".pdf", ".docx"] : familyOf(page).extensions.slice(0, 6);
  return ogCard({ first: page.name, second: "to Markdown", chips });
}
