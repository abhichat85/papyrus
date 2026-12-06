import { OG_SIZE, ogCard } from "@/lib/og-card";
import { TOOLS, findTool, toolCard } from "@/lib/tools";

/**
 * Each tool's link preview. The page sets its own Open Graph title, which
 * would otherwise drop the site's image; this card takes its place. Static
 * per tool; nothing from a visitor goes in.
 */

export const runtime = "nodejs";
export const alt = "Papyrus — a free tool";
export const size = OG_SIZE;
export const contentType = "image/png";

export function generateStaticParams() {
  return TOOLS.filter((tool) => !tool.href).map((tool) => ({ slug: tool.slug }));
}

export default async function Image({ params }: { params: Promise<{ slug: string }> }) {
  const tool = findTool((await params).slug) ?? TOOLS.find((t) => !t.href)!;
  return ogCard(toolCard(tool));
}
