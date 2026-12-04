"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

/** Type or paste a public link; the site's address goes in front of it. */
export default function LinkForm({ initial = "", compact = false }: { initial?: string; compact?: boolean }) {
  const router = useRouter();
  const [value, setValue] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      className={`link-form${compact ? " link-form--compact" : ""}`}
      onSubmit={(event) => {
        event.preventDefault();
        const text = value.trim();
        if (!text) return;
        let url: URL;
        try {
          url = new URL(/^https?:\/\//i.test(text) ? text : `https://${text}`);
        } catch {
          setError("That does not look like a link.");
          return;
        }
        setError(null);
        router.push(`/${url.toString()}`);
      }}
    >
      <label className="tool-field">
        <span className="tool-label">Or convert a public link — a PDF, a Word file, a web page</span>
        <span className="link-form-row">
          <input
            className="tool-input"
            type="text"
            inputMode="url"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder="https://arxiv.org/pdf/1706.03762"
            spellCheck={false}
          />
          <button type="submit" className="btn">
            Convert
          </button>
        </span>
      </label>
      {error && (
        <p className="tool-notice tool-notice--error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
