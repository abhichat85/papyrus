"use client";

import { useEffect, useState } from "react";
import { track } from "@/lib/analytics";
import { tokenize } from "@/lib/markdown";
import { LinkSponsorSlot } from "@/components/Sponsors";
import { capturePostHog } from "@/components/SiteAnalytics";
import { downloadText } from "@/components/tools/kit";

type Props = {
  markdown: string;
  baseline: string | null;
  filename: string;
  format: string;
  rawHref: string;
};

export default function LinkResult({ markdown, baseline, filename, format, rawHref }: Props) {
  const [view, setView] = useState<"markdown" | "before">("markdown");
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    track("url_converted", { format, view: "page" });
    capturePostHog("url_converted", { format, view: "page" });
  }, [format]);
  const lines = tokenize(markdown);
  const stem = filename.replace(/\.[^.]+$/, "") || "document";
  return (
    <div className="link-result">
      <div className="link-result-bar">
        <div className="tool-segments" role="tablist" aria-label="View">
          <button type="button" role="tab" className="tool-segment" aria-selected={view === "markdown"} onClick={() => setView("markdown")}>
            Papyrus Markdown
          </button>
          {baseline && (
            <button type="button" role="tab" className="tool-segment" aria-selected={view === "before"} onClick={() => setView("before")}>
              Plain text extraction
            </button>
          )}
        </div>
        <span className="tool-actions">
          <button
            type="button"
            className="btn btn--small"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(markdown);
                setCopied(true);
                window.setTimeout(() => setCopied(false), 1400);
                track("output_copied", { source: "link", format });
                capturePostHog("output_copied", { source: "link", format });
              } catch {
                // Clipboard refused: the text is still selectable below.
              }
            }}
          >
            {copied ? "Copied" : "Copy for ChatGPT / Claude"}
          </button>
          <button type="button" className="btn btn--ghost btn--small" onClick={() => {
              downloadText(markdown, `${stem}.md`);
              track("output_downloaded", { kind: "md", format });
              capturePostHog("output_downloaded", { kind: "md", format });
            }}>
            Download .md
          </button>
          <a className="btn btn--ghost btn--small" href={rawHref}>
            Raw
          </a>
        </span>
      </div>
      {view === "markdown" ? (
        <pre tabIndex={0} className="out link-out">
          {lines.map((line, index) => (
            <span key={index} className={line.kind}>
              {line.text}
              {"\n"}
            </span>
          ))}
        </pre>
      ) : (
        <pre tabIndex={0} className="out link-out loss">{baseline}</pre>
      )}
      <LinkSponsorSlot />
    </div>
  );
}
