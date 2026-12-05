import { formats } from "@/lib/format-pages";
import { OG_SIZE, ogCard } from "@/lib/og-card";

/** The /formats link preview: the claim, and the extensions the engine converts. */

export const runtime = "nodejs";
export const alt = "Papyrus — every supported format and where it stops";
export const size = OG_SIZE;
export const contentType = "image/png";

export default function Image() {
  const chips = formats.families
    .filter((family) => family.status === "supported")
    .map((family) => family.extensions[0]);
  return ogCard({ first: "Every format,", second: "and where it stops.", chips });
}
