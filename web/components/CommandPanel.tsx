"use client";

import { useState } from "react";
import CopyButton from "@/components/CopyButton";

export type Step = {
  name: string;
  /** One sentence: what this way in is for. */
  line: string;
  /** What gets copied. */
  command: string;
  /** What the panel shows: the command, then real output. */
  shows: string;
};

/**
 * One list of ways in on the left, the terminal card for the chosen one
 * on the right. The list is a set of tabs; the card is its panel.
 */
export default function CommandPanel({ steps, label }: { steps: Step[]; label: string }) {
  const [current, setCurrent] = useState(0);
  const step = steps[current] ?? steps[0];
  return (
    <div className="cpanel">
      <div className="cpanel-list" role="tablist" aria-label={label}>
        {steps.map((item, i) => (
          <button
            key={item.name}
            type="button"
            role="tab"
            id={`cp-tab-${i}`}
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
              document.getElementById(`cp-tab-${next}`)?.focus();
            }}
          >
            <span className="cpanel-name">{item.name}</span>
            <span className="cpanel-line">{item.line}</span>
          </button>
        ))}
      </div>
      <div className="cpanel-card" role="tabpanel" id="cp-panel" aria-labelledby={`cp-tab-${current}`}>
        <div className="cpanel-bar">
          <span>{step.name}</span>
          <CopyButton text={step.command} label="Copy command" className="btn btn--ghost btn--small" />
        </div>
        <pre className="cpanel-code">{step.shows}</pre>
      </div>
    </div>
  );
}
