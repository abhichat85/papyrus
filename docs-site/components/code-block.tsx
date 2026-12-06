"use client";

import { useRef, useState, type ComponentProps } from "react";
import { Icon } from "./icons";

/** Labels for the languages the docs use; anything else shows as written. */
const LANGUAGES: Record<string, string> = {
  sh: "shell",
  bash: "shell",
  shell: "shell",
  zsh: "shell",
  console: "shell",
  py: "python",
  python: "python",
  ts: "typescript",
  typescript: "typescript",
  js: "javascript",
  javascript: "javascript",
  json: "json",
  jsonl: "jsonl",
  yaml: "yaml",
  yml: "yaml",
  toml: "toml",
  md: "markdown",
  markdown: "markdown",
  http: "http",
  dockerfile: "dockerfile",
  text: "text",
  txt: "text",
  plaintext: "text",
};

export function languageLabel(lang: string | undefined): string {
  if (!lang) return "text";
  return LANGUAGES[lang.toLowerCase()] ?? lang.toLowerCase();
}

/**
 * A code block: a well cut into the sheet, the language at the top left
 * and a Copy button at the top right (shown on hover and on keyboard focus,
 * always on touch screens).
 */
export function CodeBlock(props: ComponentProps<"pre"> & { "data-language"?: string }) {
  const { "data-language": lang, children, ...rest } = props;
  const preRef = useRef<HTMLPreElement>(null);
  return (
    <figure className="code">
      <figcaption className="code-head">
        <span className="code-lang">{languageLabel(lang)}</span>
        <CopyButton getText={() => preRef.current?.innerText ?? ""} label="Copy code" />
      </figcaption>
      <pre ref={preRef} {...rest}>
        {children}
      </pre>
    </figure>
  );
}

export function CopyButton({
  getText,
  label,
  text = "Copy",
  className = "copy-button",
}: {
  getText: () => string | Promise<string>;
  label: string;
  text?: string;
  className?: string;
}) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef<number | undefined>(undefined);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText((await getText()).replace(/\n$/, ""));
      setState("copied");
    } catch {
      setState("failed");
    }
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setState("idle"), 1800);
  };

  const shown = state === "copied" ? "Copied" : state === "failed" ? "Copy failed" : text;
  return (
    <>
      <button type="button" className={className} onClick={copy} aria-label={state === "idle" ? label : shown} data-state={state}>
        <Icon name={state === "copied" ? "check" : "copy"} />
        <span aria-hidden="true">{shown}</span>
      </button>
      <span className="sr-only" role="status">
        {state === "idle" ? "" : shown}
      </span>
    </>
  );
}
