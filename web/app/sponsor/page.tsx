import type { Metadata } from "next";
import Frame from "@/components/Frame";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { SPONSOR_CONTACT, SPONSOR_STATS, SPONSOR_WEEKLY_PRICE } from "@/lib/sponsors";

export const metadata: Metadata = {
  title: "Sponsor Papyrus",
  description:
    "One labelled sponsor slot on Papyrus's free tools, link results and format pages. Never inside converted output, MCP or the API.",
  alternates: { canonical: "/sponsor" },
};

const PLACES = [
  ["The tools index:", "a strip across the top of every visit to the free tools."],
  ["Tool pages:", "one sponsor per category, under the tool."],
  ["Link results:", "under the converted text of a shared link."],
  ["Format pages:", "under the converter on pages like PDF to Markdown."],
  ["The README:", "a line in the open-source project's README on GitHub."],
];

const RULES = [
  ["Never inside the output.", "A sponsor never appears in converted Markdown, in MCP responses or in the API. Those carry the document and nothing else."],
  ["No document-parsing competitors.", "Products that convert or parse documents are not sold a slot."],
  ["Labelled and tagged.", "Every slot says Sponsored, links with rel=\"sponsored\", and carries UTM tags so you can see what it sent you."],
  ["Plain text.", "A name and one line in your words, under 90 characters. No images, scripts or tracking pixels."],
];

export default function SponsorPage() {
  return (
    <>
      <SiteNav />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            Put your tool in front of
            <span className="answer">people preparing documents for AI.</span>
          </h1>
          <p className="lede">
            Papyrus is free and open source. A single, clearly labelled sponsor slot on the website helps pay for it.
          </p>
        </header>

        <Frame rail="The slot" icon="tools" title="What a slot is.">
          <div className="legal">
            <p>
              A slot is a name and one line, linked to your site, shown beside the free tools. It is marked Sponsored and
              kept visually quiet, so it is never mistaken for part of a tool.
            </p>
            <p>Slots show in these places:</p>
            <ul>
              {PLACES.map(([lead, text]) => (
                <li key={lead}>
                  <strong>{lead}</strong> {text}
                </li>
              ))}
            </ul>
          </div>
        </Frame>

        {SPONSOR_STATS.length > 0 && (
          <Frame rail="Reach" icon="pages" tone="sunk" title="What it reaches.">
            <dl className="sponsor-stats">
              {SPONSOR_STATS.map((stat) => (
                <div key={stat.label}>
                  <dt>{stat.label}</dt>
                  <dd>{stat.value}</dd>
                </div>
              ))}
            </dl>
          </Frame>
        )}

        <Frame rail="Price" icon="cost" tone={SPONSOR_STATS.length > 0 ? "raised" : "sunk"} title="What it costs.">
          <div className="legal">
            <p className="sponsor-price">
              {SPONSOR_WEEKLY_PRICE ? (
                <>
                  <strong>{SPONSOR_WEEKLY_PRICE}</strong> a week
                </>
              ) : (
                <strong>Price on request</strong>
              )}
            </p>
          </div>
        </Frame>

        <Frame rail="Rules" icon="lock" tone={SPONSOR_STATS.length > 0 ? "sunk" : "raised"} title="What a sponsor never gets.">
          <div className="legal">
            <ul>
              {RULES.map(([lead, text]) => (
                <li key={lead}>
                  <strong>{lead}</strong> {text}
                </li>
              ))}
            </ul>
          </div>
        </Frame>

        <Frame rail="Get in touch" icon="link" tone={SPONSOR_STATS.length > 0 ? "raised" : "sunk"} title="Become a sponsor.">
          <div className="legal">
            {SPONSOR_CONTACT ? (
              <>
                <p>Tell us who you are and which slot you want.</p>
                <p>
                  <a className="btn" href={SPONSOR_CONTACT} rel="noopener" target="_blank">
                    Sponsor Papyrus
                  </a>
                </p>
              </>
            ) : (
              <p>Sponsorship opens soon.</p>
            )}
          </div>
        </Frame>
      </main>
      <SiteFooter />
    </>
  );
}
