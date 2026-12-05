import type { Metadata } from "next";
import Converter from "@/components/Converter";
import Ico from "@/components/Ico";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";

export const metadata: Metadata = {
  title: "Convert files to Markdown — Papyrus Cloud",
  description:
    "Convert up to 20 PDFs, Word files, decks and spreadsheets to clean Markdown in your browser. Download each file, all of them as a ZIP, or the agent package with the IR, chunks and manifest. No sign-up, no LLM, and uploads are never stored.",
  alternates: { canonical: "/convert" },
};

export default function ConvertPage() {
  return (
    <>
      <SiteNav current="convert" />
      <main className="shell convert-page">
        <header className="convert-head">
          <h1 className="display">
            Drop your files.
            <span className="answer">Download Markdown.</span>
          </h1>
          <p className="lede">
            Papyrus Cloud converts up to 20 files at a time, one after another, with the open-source engine
            from Papyrus Core. Take each file&rsquo;s Markdown, all of them in one ZIP, or the agent package: the
            Markdown, the document IR, its chunks and a manifest.
          </p>
        </header>

        <div className="convert-app" id="convert">
          <Converter entry="convert" />
        </div>

        <p className="convert-privacy">
          <Ico name="privacy" />
          <span>
            Uploads are never stored: each file is converted in memory and discarded, and the ZIPs are built in your
            browser. No LLM reads your files.
          </span>
        </p>
      </main>
      <SiteFooter />
    </>
  );
}
