import type { Metadata } from "next";
import DocBody from "@/components/DocBody";
import Frame from "@/components/Frame";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { linkBaseFor, readContent, splitTitle } from "@/lib/content";
import { GITHUB } from "@/lib/site";

export const metadata: Metadata = {
  title: "Benchmark — Papyrus",
  description:
    "Papyrus against MarkItDown, Docling, Marker and MinerU on 37 real public documents, scored against ground truth from the source files, plus a large-document profile.",
  alternates: { canonical: "/benchmark" },
};

export default function BenchmarkPage() {
  const results = splitTitle(readContent("RESULTS"));
  const profile = splitTitle(readContent("PROFILE"));
  return (
    <>
      <SiteNav />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            Measured, not claimed.
            <span className="answer">Here is how.</span>
          </h1>
          <p className="lede">
            The benchmark runs on real public documents and is scored against ground truth taken from the source
            files, never from any tool&rsquo;s output. The page is the repo&rsquo;s own{" "}
            <a href={`${GITHUB}/tree/main/bench`}>bench/</a> write-up, so you can rerun it.
          </p>
        </header>
        <Frame id="results" rail="Results" icon="benchmark" title={results.title}>
          <DocBody markdown={results.body} linkBase={linkBaseFor("RESULTS")} />
        </Frame>
        <Frame rail="Large documents" icon="docs" tone="sunk" title={profile.title}>
          <DocBody markdown={profile.body} linkBase={linkBaseFor("PROFILE")} />
        </Frame>
      </main>
      <SiteFooter />
    </>
  );
}
