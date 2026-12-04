"use client";

import { useState } from "react";
import Ico, { type IconName } from "@/components/Ico";

/** Copies `text`, and says so for two seconds. */
export default function CopyButton({
  text,
  label = "Copy",
  copied = "Copied",
  className = "btn",
  icon,
}: {
  text: string;
  label?: string;
  copied?: string;
  className?: string;
  /** A leading mark: `true` for the copy mark, or a named icon. It turns to a check once copied. */
  icon?: IconName | boolean;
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
      {icon ? <Ico name={done ? "check" : icon === true ? "copy" : icon} /> : null}
      <span aria-live="polite">{done ? copied : label}</span>
    </button>
  );
}
