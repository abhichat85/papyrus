import type { ToolCategory } from "@/lib/tools";

/**
 * Sponsor slots, edited by hand and redeployed per deal. Nothing here is
 * shown until it is filled in: an empty slot renders nothing, and the
 * "Your brand here" tile appears only once SPONSOR_CONTACT is set.
 */

export type Sponsor = {
  name: string;
  /** One line, in the sponsor's words, under 90 characters. */
  line: string;
  href: string;
};

/** The strip across the top of /tools. */
export const STRIP: Sponsor[] = [];

/** One sponsor per tool category, shown on that category's tool pages. */
export const SLOTS: Partial<Record<ToolCategory, Sponsor>> = {};

/** The one sponsor on a shared link's result page, below the converted text. */
export const LINK_SLOT: Sponsor | null = null;

/** One sponsor per format page, keyed by the page's slug (pdf, word, excel, ...). */
export const FORMAT_SLOTS: Partial<Record<string, Sponsor>> = {};

/**
 * Where "Your brand here" points: an X profile, a mailto: link or a form.
 * Set NEXT_PUBLIC_SPONSOR_CONTACT in the deployment (it is public).
 */
export const SPONSOR_CONTACT = process.env.NEXT_PUBLIC_SPONSOR_CONTACT ?? "";

/** Weekly price shown on /sponsor, set in the deployment. Empty means "Price on request". */
export const SPONSOR_WEEKLY_PRICE = process.env.NEXT_PUBLIC_SPONSOR_WEEKLY_PRICE ?? "";

/**
 * Real, measured numbers for /sponsor, filled in by hand once they exist
 * ({ label: "Conversions a week", value: "..." }). Empty hides the block.
 */
export const SPONSOR_STATS: { label: string; value: string }[] = [];

/** Document-parsing products are never sold a slot: they compete with Papyrus. */
export const EXCLUDED_SPONSORS = [
  "LlamaParse",
  "Reducto",
  "Unstructured",
  "Docling",
  "Marker",
  "MinerU",
  "Mistral OCR",
  "MarkItDown",
];

/** The sponsor's link with UTM tags, so they can see what this slot sent them. */
export function sponsorHref(sponsor: Sponsor, slot: string): string {
  try {
    const url = new URL(sponsor.href);
    url.searchParams.set("utm_source", "papyrus");
    url.searchParams.set("utm_medium", "sponsor");
    url.searchParams.set("utm_campaign", slot);
    return url.toString();
  } catch {
    return sponsor.href;
  }
}
