"use client";

import { CopyButton } from "./code-block";
import { Icon } from "./icons";

/**
 * Beside the page title: copy the page as Markdown, open that Markdown, or
 * open an assistant in a new tab with a prompt that points at it. The
 * Markdown is the same file /llms-full.txt is built from (`/<page>.md`).
 */
export function PageActions({ markdownPath, absoluteMarkdownUrl }: { markdownPath: string; absoluteMarkdownUrl: string }) {
  const prompt = `Read ${absoluteMarkdownUrl} and answer my questions about it.`;
  const q = encodeURIComponent(prompt);
  return (
    <div className="page-actions" role="group" aria-label="Page actions">
      <CopyButton
        className="action"
        label="Copy page as Markdown"
        text="Copy page"
        getText={async () => {
          const response = await fetch(markdownPath);
          if (!response.ok) throw new Error(String(response.status));
          return response.text();
        }}
      />
      <a className="action" href={markdownPath}>
        <Icon name="file-text" />
        View Markdown
      </a>
      <a className="action" href={`https://chatgpt.com/?hints=search&q=${q}`} target="_blank" rel="noreferrer">
        <Icon name="message-square" />
        Open in ChatGPT
        <span className="sr-only"> (opens in a new tab)</span>
      </a>
      <a className="action" href={`https://claude.ai/new?q=${q}`} target="_blank" rel="noreferrer">
        <Icon name="message-square" />
        Open in Claude
        <span className="sr-only"> (opens in a new tab)</span>
      </a>
    </div>
  );
}
