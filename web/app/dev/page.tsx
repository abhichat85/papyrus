import type { Metadata } from "next";
import Link from "next/link";
import CommandPanel, { type Step } from "@/components/CommandPanel";
import Frame from "@/components/Frame";
import Ico, { type IconName } from "@/components/Ico";
import HostingTable from "@/components/HostingTable";
import ProductHero from "@/components/ProductHero";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { FREE_LIMITS } from "@/lib/plans";
import { DEV_ACCESS_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: "Papyrus Dev — the document-to-Markdown API",
  description:
    "Send a file, get Markdown, chunks and the document structure back. The Papyrus engine as a hosted API. Private beta: request access.",
};

const CALLS: Step[] = [
  {
    id: "curl",
    name: "curl",
    line: "One request from any terminal or script.",
    command: `curl -H "Authorization: Bearer $PAPYRUS_API_KEY" -F file=@report.pdf "$PAPYRUS_API_URL/v1/convert"`,
    shows: `$ curl -H "Authorization: Bearer $PAPYRUS_API_KEY" \\
       -F file=@report.pdf "$PAPYRUS_API_URL/v1/convert"

{
  "markdown": "# Annual Report 2025\\n\\n## Executive Summary…",
  "title": "Annual Report 2025",
  "format": "pdf",
  "word_count": 11482,
  "warnings": []
}`,
  },
  {
    id: "typescript",
    name: "TypeScript",
    line: "No Python needed: call it from Node, Deno or the edge.",
    command: `const form = new FormData();
form.append("file", file);
const res = await fetch(\`\${process.env.PAPYRUS_API_URL}/v1/convert\`, {
  method: "POST",
  headers: { Authorization: \`Bearer \${process.env.PAPYRUS_API_KEY}\` },
  body: form,
});
const { markdown } = await res.json();`,
    shows: `const form = new FormData();
form.append("file", file);

const res = await fetch(\`\${process.env.PAPYRUS_API_URL}/v1/convert\`, {
  method: "POST",
  headers: { Authorization: \`Bearer \${process.env.PAPYRUS_API_KEY}\` },
  body: form,
});

const { markdown } = await res.json();`,
  },
  {
    id: "chunks",
    name: "Chunks for RAG",
    line: "Pieces ready to embed, each with its heading and page.",
    command: `curl -H "Authorization: Bearer $PAPYRUS_API_KEY" -F file=@report.pdf "$PAPYRUS_API_URL/v1/chunk"`,
    shows: `$ curl … -F file=@report.pdf "$PAPYRUS_API_URL/v1/chunk"

{
  "chunk_count": 38,
  "chunks": [
    {
      "text": "Revenue grew 41% year over year…",
      "heading_path": ["Annual Report 2025", "Executive Summary"],
      "page": 3,
      "token_estimate": 212
    },
    …
  ]
}`,
  },
];

const LIMIT_ICONS: Record<string, IconName> = {
  "Pages a month": "pages",
  "File size": "size",
  "Pages per document": "formats",
  Requests: "status",
  "Active keys": "key",
};

export default function DevPage() {
  return (
    <>
      <SiteNav current="dev" />
      <main>
        <ProductHero
          product="Papyrus Dev"
          title={
            <>
              One call.
              <span className="answer">Markdown back.</span>
            </>
          }
          lede="Papyrus Dev is the Papyrus engine as a hosted API. Send any file and get Markdown, retrieval chunks and the document's structure, from any language, with nothing to install or run."
          action={
            <>
              <div className="phero-row">
                <Link className="btn btn--large" href={DEV_ACCESS_URL} id="access">
                  <Ico name="key" />
                  Request beta access
                </Link>
                <Link className="text-link" href="/core">
                  Or run it yourself, free
                </Link>
              </div>
              <p className="phero-fine">Private beta: sign in with GitHub to request access. The engine is the same open source as Papyrus Core.</p>
            </>
          }
          floors={[
            { label: "your request", note: "a file, over HTTPS", face: "bytes" },
            { label: "key check", note: "your key, your limits", face: "key" },
            { label: "Document IR", note: "headings, tables, lists, pages", face: "grooves", wood: true },
            { label: "JSON response", note: "Markdown, chunks, IR", face: "json" },
          ]}
          caption="POST /v1/convert · uploads never stored"
          surfaces={[
            { label: "curl", href: "#curl", icon: "curl" },
            { label: "TypeScript", href: "#typescript", icon: "typescript" },
            { label: "Chunks for RAG", href: "#chunks", icon: "chunks" },
          ]}
        />

        <Frame
          id="call"
          rail="First call"
          icon="curl"
          title="Send a file. Read the answer."
          lede="Set PAPYRUS_API_URL to the address in your beta invite and PAPYRUS_API_KEY to a key from your dashboard. The API is the same one you can run yourself with Papyrus Core."
        >
          <CommandPanel steps={CALLS} label="Ways to call Papyrus Dev" />
        </Frame>

        <Frame
          id="limits"
          rail="The beta"
          icon="beta"
          title="What the beta gives you."
          lede="The Free plan we're starting the beta with. Paid plans with more pages are coming."
        >
          <table className="ledger ledger--wide">
            <tbody>
              {FREE_LIMITS.map(([label, figure]) => (
                <tr key={label}>
                  <th scope="row"><span className="with-ico"><Ico name={LIMIT_ICONS[label] ?? "check"} />{label}</span></th>
                  <td>{figure}</td>
                </tr>
              ))}
              <tr><th scope="row"><span className="with-ico"><Ico name="privacy" />Your files</span></th><td>converted in memory, never stored</td></tr>
              <tr><th scope="row"><span className="with-ico"><Ico name="key" />Every response</span></th><td>a request ID, and the pages it counted</td></tr>
            </tbody>
          </table>
        </Frame>

        <Frame rail="Compared" icon="side" title="Dev, Core or Cloud." lede="Pick by who you want running it.">
          <HostingTable current="dev" />
        </Frame>
      </main>
      <SiteFooter />
    </>
  );
}
