"use client";

import { useState } from "react";

/** Copies `text`, and says so for two seconds. */
export default function CopyButton({
  text,
  label = "Copy",
  copied = "Copied",
  className = "btn",
}: {
  text: string;
  label?: string;
  copied?: string;
  className?: string;
}) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className={className}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setDone(true);
          setTimeout(() => setDone(false), 2000);
        } catch {
          setDone(false);
        }
      }}
    >
      <span aria-live="polite">{done ? copied : label}</span>
    </button>
  );
}
