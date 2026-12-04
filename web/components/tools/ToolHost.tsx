"use client";

import dynamic from "next/dynamic";
import { useRef, type ComponentType } from "react";
import { track } from "@/lib/analytics";

/**
 * Loads only the code for the tool on the page. Every tool runs in the
 * browser, so none of them is rendered on the server.
 */
const loading = () => <p className="tool-loading">Loading the tool…</p>;
const load = (factory: () => Promise<ComponentType>) => dynamic(factory, { ssr: false, loading });

const TOOLS: Record<string, ComponentType> = {
  "token-counter": load(() => import("./ai").then((m) => m.TokenCounter)),
  "context-splitter": load(() => import("./ai").then((m) => m.ContextSplitter)),
  "clean-pdf-text": load(() => import("./ai").then((m) => m.CleanPdfText)),
  "markdown-preview": load(() => import("./markdown").then((m) => m.MarkdownPreview)),
  "html-to-markdown": load(() => import("./markdown").then((m) => m.HtmlToMarkdown)),
  "word-counter": load(() => import("./text").then((m) => m.WordCounter)),
  "case-converter": load(() => import("./text").then((m) => m.CaseConverter)),
  "remove-duplicate-lines": load(() => import("./text").then((m) => m.RemoveDuplicateLines)),
  "sort-lines": load(() => import("./text").then((m) => m.SortLines)),
  "find-and-replace": load(() => import("./text").then((m) => m.FindAndReplace)),
  "text-diff": load(() => import("./text").then((m) => m.TextDiff)),
  "csv-to-markdown": load(() => import("./data").then((m) => m.CsvToMarkdown)),
  "csv-json": load(() => import("./data").then((m) => m.CsvJson)),
  "json-formatter": load(() => import("./data").then((m) => m.JsonFormatter)),
  "merge-pdf": load(() => import("./pdf").then((m) => m.MergePdf)),
  "extract-pdf-pages": load(() => import("./pdf").then((m) => m.ExtractPdfPages)),
  "rotate-pdf": load(() => import("./pdf").then((m) => m.RotatePdf)),
  "images-to-pdf": load(() => import("./pdf").then((m) => m.ImagesToPdf)),
  "compress-image": load(() => import("./images").then((m) => m.CompressImage)),
  "resize-image": load(() => import("./images").then((m) => m.ResizeImage)),
  "convert-image": load(() => import("./images").then((m) => m.ConvertImage)),
  "citation-formatter": load(() => import("./study").then((m) => m.CitationFormatter)),
  "pomodoro-timer": load(() => import("./study").then((m) => m.Pomodoro)),
};

export const HOSTED_TOOLS = Object.keys(TOOLS);

export default function ToolHost({ slug }: { slug: string }) {
  const Tool = TOOLS[slug];
  const counted = useRef(false);
  const used = () => {
    if (counted.current) return;
    counted.current = true;
    track("tool_used", { slug });
  };
  if (!Tool) return null;
  return (
    <div onInputCapture={used} onChangeCapture={used} onDropCapture={used}>
      <Tool />
    </div>
  );
}
