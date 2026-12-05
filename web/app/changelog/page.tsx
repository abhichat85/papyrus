import type { Metadata } from "next";
import DocBody from "@/components/DocBody";
import Frame from "@/components/Frame";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { linkBaseFor, readContent, splitTitle } from "@/lib/content";

export const metadata: Metadata = {
  title: "Changelog — Papyrus",
  description: "Every notable change to Papyrus, release by release.",
  alternates: { canonical: "/changelog" },
};

export default function ChangelogPage() {
  const { body } = splitTitle(readContent("CHANGELOG"));
  return (
    <>
      <SiteNav />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            What changed.
            <span className="answer">Release by release.</span>
          </h1>
          <p className="lede">
            This is the repo&rsquo;s own CHANGELOG.md, in the Keep a Changelog format, under Semantic Versioning.
          </p>
        </header>
        <Frame rail="Changelog" icon="docs" title="Every notable change.">
          <DocBody markdown={body} linkBase={linkBaseFor("CHANGELOG")} />
        </Frame>
      </main>
      <SiteFooter />
    </>
  );
}
