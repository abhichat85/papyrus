"use client";

import DOMPurify from "dompurify";
import { marked } from "marked";
import TurndownService from "turndown";
import { gfm } from "turndown-plugin-gfm";
import { useMemo, useState } from "react";
import { Check, Notice, Options, Pair, TextInput, TextOutput } from "./kit";

marked.setOptions({ gfm: true, breaks: false });

export function MarkdownPreview() {
  const [text, setText] = useState("");
  // Rendered from the visitor's own text, and still sanitised: pasted
  // Markdown can carry raw HTML, and none of it gets to run.
  const html = useMemo(() => (text.trim() ? DOMPurify.sanitize(marked.parse(text, { async: false }) as string) : ""), [text]);
  return (
    <div className="tool-body">
      <Pair>
        <TextInput label="Markdown" value={text} onChange={setText} placeholder={"# A heading\n\n| Metric | 2025 |\n| --- | ---: |\n| Revenue | 14.1M |"} rows={18} />
        <div className="tool-field">
          <span className="tool-label">Preview</span>
          {html ? (
            <div className="md-preview" dangerouslySetInnerHTML={{ __html: html }} />
          ) : (
            <div className="md-preview md-preview--empty">The rendered page appears here.</div>
          )}
        </div>
      </Pair>
    </div>
  );
}

function converter(keepLinks: boolean, keepImages: boolean) {
  const service = new TurndownService({
    headingStyle: "atx",
    codeBlockStyle: "fenced",
    bulletListMarker: "-",
    emDelimiter: "_",
  });
  service.use(gfm);
  service.remove(["script", "style", "noscript", "iframe"]);
  if (!keepLinks) service.addRule("plain-links", { filter: "a", replacement: (content) => content });
  if (!keepImages) service.remove("img");
  return service;
}

export function HtmlToMarkdown() {
  const [html, setHtml] = useState("");
  const [keepLinks, setKeepLinks] = useState(true);
  const [keepImages, setKeepImages] = useState(false);
  const [pasted, setPasted] = useState(false);
  const markdown = useMemo(() => {
    if (!html.trim()) return "";
    try {
      // Turndown pads list markers to four columns ("-   item"); one space reads better.
      return converter(keepLinks, keepImages)
        .turndown(html)
        .replace(/^(\s*)([-*+]|\d+\.) {2,}/gm, "$1$2 ")
        .trim();
    } catch {
      return "";
    }
  }, [html, keepLinks, keepImages]);
  return (
    <div className="tool-body">
      <Options>
        <Check label="Keep links" checked={keepLinks} onChange={setKeepLinks} />
        <Check label="Keep images" checked={keepImages} onChange={setKeepImages} />
      </Options>
      <Pair>
        <label
          className="tool-field"
          onPaste={(event) => {
            // Copying from a web page puts formatted HTML on the clipboard;
            // use that rather than the plain text the textarea would get.
            const rich = event.clipboardData.getData("text/html");
            if (rich) {
              event.preventDefault();
              setHtml(rich);
              setPasted(true);
            }
          }}
        >
          <span className="tool-label">HTML — or paste straight from a web page</span>
          <textarea
            className="tool-textarea"
            rows={16}
            spellCheck={false}
            value={html}
            placeholder={"<h2>Title</h2>\n<p>Some <strong>bold</strong> text.</p>"}
            onChange={(event) => {
              setHtml(event.target.value);
              setPasted(false);
            }}
          />
        </label>
        <TextOutput label="Markdown" value={markdown} filename="converted.md" rows={16} />
      </Pair>
      {pasted && <Notice>Converted the formatting you pasted, not just its text.</Notice>}
    </div>
  );
}
