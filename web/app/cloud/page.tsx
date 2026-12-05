import type { Metadata } from "next";
import Link from "next/link";
import Frame from "@/components/Frame";
import Ico from "@/components/Ico";
import HostingTable from "@/components/HostingTable";
import LinkForm from "@/components/LinkForm";
import ProductHero from "@/components/ProductHero";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { HOSTED_FILE_LABEL, HOSTED_PDF_PAGES } from "@/lib/limits";
import { CONVERT_HREF, TEAMS_URL } from "@/lib/site";
import { TOOLS } from "@/lib/tools";

export const metadata: Metadata = {
  title: "Papyrus Cloud — convert any file to Markdown in your browser",
  description:
    "Drop a PDF, Word file, deck or spreadsheet and get clean Markdown for ChatGPT or Claude. No install, no sign-up, uploads never stored. Plus free tools.",
};

const FEATURED = ["markdown-preview", "html-to-markdown", "merge-pdf", "csv-to-markdown", "token-counter", "context-splitter"];

export default function CloudPage() {
  const tools = FEATURED.map((slug) => TOOLS.find((tool) => tool.slug === slug)).filter(
    (tool): tool is (typeof TOOLS)[number] => Boolean(tool),
  );
  return (
    <>
      <SiteNav current="cloud" />
      <main>
        <ProductHero
          product="Papyrus Cloud"
          title={
            <>
              Drop a file.
              <span className="answer">Get clean Markdown.</span>
            </>
          }
          lede="Papyrus Cloud is Papyrus in your browser. Turn the PDF, deck or spreadsheet your AI keeps mangling into Markdown it can read, with the headings and tables kept. No install, no sign-up, and uploads are never stored."
          action={
            <>
              <div className="phero-row">
                <Link className="btn btn--large" href={CONVERT_HREF}>
                  <Ico name="upload" />
                  Convert a file
                </Link>
                <Link className="text-link" href="/tools">
                  Or try a free tool
                </Link>
              </div>
              <p className="phero-fine">Up to {HOSTED_FILE_LABEL}, and the first {HOSTED_PDF_PAGES} pages of a PDF.</p>
            </>
          }
          floors={[
            { label: "your upload", note: "PDF, Word, slides, sheets and more", face: "drop" },
            { label: "the engine", note: "the same open-source Papyrus Core", face: "lines" },
            { label: "Document IR", note: "headings, tables, lists, pages", face: "grooves", wood: true },
            { label: "your Markdown", note: "copy it, download it, share it", face: "markdown" },
          ]}
          caption="drop a file · uploads never stored"
        />

        <Frame
          id="link"
          rail="Any link"
          icon="link"
          title="Or put this site in front of a link."
          lede="Paste the address of any public PDF or document, or type our address in front of it in your browser bar. The converted Markdown is cached for a day so a shared link stays fast."
        >
          <div className="link-demo">
            <p className="link-demo-url">
              <code>papyrus-web.vercel.app/</code>
              <code className="link-demo-target">https://arxiv.org/pdf/1706.03762</code>
            </p>
            <LinkForm compact />
          </div>
        </Frame>

        <Frame
          rail="Free tools"
          icon="tools"
          title="Small jobs, done in your browser."
          lede="The tools run on your device. Nothing is uploaded, except to the converter itself."
        >
          <ul className="toolrow">
            {tools.map((tool) => (
              <li key={tool.slug}>
                <Link href={`/tools/${tool.slug}`}>
                  <span className="toolrow-name">
                    <Ico name="tools" />
                    {tool.title}
                  </span>
                  <span className="toolrow-line">{tool.summary}</span>
                </Link>
              </li>
            ))}
          </ul>
          <p className="frame-more">
            <Link className="text-link" href="/tools">
              All {TOOLS.length} tools
            </Link>
          </p>
        </Frame>

        <Frame rail="Compared" icon="side" title="Cloud, Core or Dev." lede="The same engine underneath all three.">
          <HostingTable current="cloud" />
        </Frame>

        <Frame
          rail="For teams"
          icon="team"
          tone="sunk"
          title="A private Papyrus for your team."
          lede="Managed deployments of Papyrus Cloud, in your own region and on your own instance, are planned. If your team needs one, tell us what you need."
        >
          <div className="close-actions">
            <a className="btn btn--ghost" href={TEAMS_URL}>
              <Ico name="team" />
              Tell us what your team needs
            </a>
          </div>
        </Frame>
      </main>
      <SiteFooter />
    </>
  );
}
