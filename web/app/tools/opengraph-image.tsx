import { OG_SIZE, ogCard } from "@/lib/og-card";
import { CATEGORIES, TOOLS } from "@/lib/tools";

/** The /tools link preview: how many tools, and their groups. */

export const runtime = "nodejs";
export const alt = "Papyrus — free tools for text, data and documents";
export const size = OG_SIZE;
export const contentType = "image/png";

export default function Image() {
  return ogCard({
    first: `${TOOLS.length} free tools.`,
    second: "Nothing to sign up for.",
    chips: CATEGORIES.map((category) => category.title),
    points: ["Free", "No sign-up", "Most run in your browser"],
  });
}
