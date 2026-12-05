"use client";

import { track } from "@/lib/analytics";
import { FORMAT_SLOTS, LINK_SLOT, SLOTS, SPONSOR_CONTACT, STRIP, sponsorHref, type Sponsor } from "@/lib/sponsors";
import type { ToolCategory } from "@/lib/tools";

function SponsorLink({ sponsor, slot }: { sponsor: Sponsor; slot: string }) {
  return (
    <a
      className="sponsor"
      href={sponsorHref(sponsor, slot)}
      rel="sponsored noopener"
      target="_blank"
      onClick={() => track("sponsor_clicked", { sponsor: sponsor.name, slot })}
    >
      <span className="sponsor-name">{sponsor.name}</span>
      <span className="sponsor-line">{sponsor.line}</span>
    </a>
  );
}

function BrandHere() {
  if (!SPONSOR_CONTACT) return null;
  return (
    <a className="sponsor sponsor--open" href={SPONSOR_CONTACT} rel="noopener" target="_blank">
      <span className="sponsor-name">+ Your brand here</span>
      <span className="sponsor-line">Reach people getting documents ready for AI.</span>
    </a>
  );
}

/** The strip on /tools. Renders nothing until there is something to show. */
export function SponsorStrip() {
  if (!STRIP.length && !SPONSOR_CONTACT) return null;
  return (
    <aside className="sponsor-strip" aria-label="Sponsors">
      <span className="sponsor-label">{STRIP.length ? "Sponsored by" : "Sponsorship"}</span>
      <div className="sponsor-row">
        {STRIP.map((sponsor) => (
          <SponsorLink key={sponsor.name} sponsor={sponsor} slot="tools-strip" />
        ))}
        <BrandHere />
      </div>
    </aside>
  );
}

/** One slot on a tool page, for the tool's category. */
export function SponsorSlot({ category }: { category: ToolCategory }) {
  const sponsor = SLOTS[category];
  if (!sponsor) return null;
  return (
    <aside className="sponsor-slot" aria-label="Sponsor">
      <span className="sponsor-label">Sponsored</span>
      <SponsorLink sponsor={sponsor} slot={`category-${category}`} />
    </aside>
  );
}

/** The slot under a shared link's converted text. Never inside the output itself. */
export function LinkSponsorSlot() {
  if (!LINK_SLOT) return null;
  return (
    <aside className="sponsor-slot" aria-label="Sponsor">
      <span className="sponsor-label">Sponsored</span>
      <SponsorLink sponsor={LINK_SLOT} slot="link-result" />
    </aside>
  );
}

/** The slot on a format page, below the converter. */
export function FormatSponsorSlot({ slug }: { slug: string }) {
  const sponsor = FORMAT_SLOTS[slug];
  if (!sponsor) return null;
  return (
    <aside className="sponsor-slot shell" aria-label="Sponsor">
      <span className="sponsor-label">Sponsored</span>
      <SponsorLink sponsor={sponsor} slot={`format-${slug}`} />
    </aside>
  );
}
