"use client";

import { useEffect, useState } from "react";
import CopyButton from "@/components/CopyButton";
import Ico, { type IconName } from "@/components/Ico";

export type Step = {
  /** Its address on the page: #cli selects and scrolls to this tab. */
  id: string;
  name: string;
  /** One sentence: what this way in is for. */
  line: string;
  /** What gets copied. */
  command: string;
  /** What the panel shows: the command, then real output. */
  shows: string;
};

/** Each way in keeps one mark wherever it appears: tab, card bar, hero shortcut. */
export const WAY_ICONS: Record<string, IconName> = {
  cli: "cli",
  python: "python",
  mcp: "mcp",
  docker: "docker",
  http: "http",
  curl: "curl",
  typescript: "typescript",
  chunks: "chunks",
};

const wayIcon = (id: string): IconName => WAY_ICONS[id] ?? "cli";

/**
 * One list of ways in on the left, the terminal card for the chosen one
 * on the right. The list is a set of tabs; the card is its panel.
 */
export default function CommandPanel({ steps, label }: { steps: Step[]; label: string }) {
  const [current, setCurrent] = useState(0);
  const step = steps[current] ?? steps[0];

  useEffect(() => {
    const pick = () => {
      const index = steps.findIndex((item) => `#${item.id}` === window.location.hash);
      if (index >= 0) setCurrent(index);
    };
    pick();
    window.addEventListener("hashchange", pick);
    return () => window.removeEventListener("hashchange", pick);
  }, [steps]);
  return (
    <div className="cpanel">
      <div className="cpanel-list" role="tablist" aria-label={label}>
        {steps.map((item, i) => (
          <button
            key={item.name}
            type="button"
            role="tab"
            id={item.id}
            aria-selected={i === current}
            aria-controls="cp-panel"
            tabIndex={i === current ? 0 : -1}
            className="cpanel-tab"
            onClick={() => setCurrent(i)}
            onKeyDown={(event) => {
              if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
              event.preventDefault();
              const next = (i + (event.key === "ArrowDown" ? 1 : steps.length - 1)) % steps.length;
              setCurrent(next);
              document.getElementById(steps[next]?.id ?? "")?.focus();
            }}
          >
            <span className="cpanel-name">
              <Ico name={wayIcon(item.id)} />
              {item.name}
            </span>
            <span className="cpanel-line">{item.line}</span>
          </button>
        ))}
      </div>
      <div className="cpanel-card" role="tabpanel" id="cp-panel" aria-labelledby={step.id}>
        <div className="cpanel-bar">
          <span className="with-ico">
            <Ico name={wayIcon(step.id)} />
            {step.name}
          </span>
          <CopyButton text={step.command} label="Copy command" icon className="btn btn--ghost btn--small" />
        </div>
        <pre tabIndex={0} className="cpanel-code">{step.shows}</pre>
      </div>
    </div>
  );
}
