import type { Metadata } from "next";
import Link from "next/link";
import LinkForm from "@/components/LinkForm";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { SponsorStrip } from "@/components/Sponsors";
import { CATEGORIES, TOOLS, toolHref } from "@/lib/tools";

export const metadata: Metadata = {
  title: `${TOOLS.length} free tools for text, data and documents — Papyrus`,
  description:
    "Count tokens, clean PDF text, split documents for a context window, convert CSV, JSON and Markdown. Free, no sign-up, and everything but the file converter runs in your browser.",
  alternates: { canonical: "/tools" },
  openGraph: {
    title: `${TOOLS.length} free tools for text, data and documents — Papyrus`,
    description: "Count tokens, clean PDF text, split documents for a context window, convert CSV, JSON and Markdown. Free, no sign-up.",
    type: "website",
    url: "/tools",
  },
};

export default function ToolsIndex() {
  return (
    <>
      <SiteNav current="tools" />
      <main className="shell tools-index">
        <header className="tools-hero">
          <h1 className="display">
            {TOOLS.length} free tools.
            <span className="answer">Nothing to sign up for.</span>
          </h1>
          <p className="lede">
            For getting documents and text into shape for AI, and for the small jobs around it. Everything runs in your
            browser except the file converter, which converts on our server and keeps nothing.
          </p>
          <LinkForm />
        </header>

        <SponsorStrip />

        {CATEGORIES.map((category) => {
          const tools = TOOLS.filter((tool) => tool.category === category.key);
          if (!tools.length) return null;
          return (
            <section key={category.key} className="tools-group" aria-labelledby={`group-${category.key}`}>
              <div className="tools-group-head">
                <h2 id={`group-${category.key}`}>{category.title}</h2>
                <p>{category.blurb}</p>
              </div>
              <ul className="tools-list">
                {tools.map((tool) => (
                  <li key={tool.slug}>
                    <Link href={toolHref(tool)} className={`tool-card${tool.runs === "server" ? " tool-card--feature" : ""}`}>
                      <span className="tool-card-title">{tool.title}</span>
                      <span className="tool-card-summary">{tool.summary}</span>
                      <span className="tool-badge">{tool.runs === "browser" ? "Runs in your browser" : "Converted on our server, never stored"}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </main>
      <SiteFooter />
    </>
  );
}
