"use client";

import { useMemo, useState } from "react";
import {
  CONTEXT_WINDOWS,
  cleanPdfText,
  estimateTokens,
  formatTokens,
  splitForContext,
  textStats,
} from "@/lib/text-tools";
import { Check, NumberField, Options, OutputActions, Pair, Stats, TextInput, TextOutput } from "./kit";

export function TokenCounter() {
  const [text, setText] = useState("");
  const tokens = estimateTokens(text);
  const stats = textStats(text);
  return (
    <div className="tool-body">
      <TextInput label="Text" value={text} onChange={setText} placeholder="Paste a prompt, a document, a transcript…" rows={14} />
      <Stats
        items={[
          { label: "Tokens (estimate)", value: tokens.toLocaleString() },
          { label: "Words", value: stats.words.toLocaleString() },
          { label: "Characters", value: stats.characters.toLocaleString() },
        ]}
      />
      <div className="tool-fits">
        <span className="tool-label">Context windows it fits</span>
        <ul>
          {CONTEXT_WINDOWS.map((size) => {
            const share = tokens / size;
            return (
              <li key={size} data-fits={tokens > 0 && share <= 1 ? "yes" : tokens > 0 ? "no" : "idle"}>
                <span className="tool-fit-size">{formatTokens(size)}</span>
                <span className="tool-fit-bar" aria-hidden="true">
                  <i style={{ width: `${Math.min(100, share * 100)}%` }} />
                </span>
                <span className="tool-fit-note">
                  {tokens === 0 ? "—" : share <= 1 ? `${Math.max(1, Math.round(share * 100))}% used` : `${share.toFixed(1)}× too long`}
                </span>
              </li>
            );
          })}
        </ul>
      </div>
      <p className="tool-footnote">
        An estimate at about four characters per token, the usual rule for English. Each model counts slightly
        differently; code and other languages use more tokens per word.
      </p>
    </div>
  );
}

export function ContextSplitter() {
  const [text, setText] = useState("");
  const [budget, setBudget] = useState(2000);
  const chunks = useMemo(() => (text.trim() ? splitForContext(text, budget) : []), [text, budget]);
  return (
    <div className="tool-body">
      <Options>
        <NumberField label="Tokens per chunk" value={budget} onChange={setBudget} min={50} step={100} />
      </Options>
      <TextInput label="Long text" value={text} onChange={setText} placeholder="Paste a long document…" rows={10} />
      {chunks.length > 0 && (
        <>
          <Stats
            items={[
              { label: "Chunks", value: String(chunks.length) },
              { label: "Tokens in all (estimate)", value: estimateTokens(text).toLocaleString() },
            ]}
          />
          <ol className="tool-chunks">
            {chunks.map((chunk, index) => (
              <li key={index}>
                <div className="tool-output-head">
                  <span className="tool-label">
                    Chunk {index + 1} of {chunks.length} · ≈{estimateTokens(chunk).toLocaleString()} tokens
                  </span>
                  <OutputActions value={chunk} />
                </div>
                <pre tabIndex={0} className="tool-pre">{chunk}</pre>
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  );
}

export function CleanPdfText() {
  const [text, setText] = useState("");
  const [joinLines, setJoinLines] = useState(true);
  const [dehyphenate, setDehyphenate] = useState(true);
  const [dropPageNumbers, setDropPageNumbers] = useState(true);
  const out = useMemo(
    () => cleanPdfText(text, { joinLines, dehyphenate, dropPageNumbers }),
    [text, joinLines, dehyphenate, dropPageNumbers],
  );
  return (
    <div className="tool-body">
      <Options>
        <Check label="Join broken lines" checked={joinLines} onChange={setJoinLines} />
        <Check label="Rejoin hyphenated words" checked={dehyphenate} onChange={setDehyphenate} />
        <Check label="Remove page numbers" checked={dropPageNumbers} onChange={setDropPageNumbers} />
      </Options>
      <Pair>
        <TextInput label="Pasted from a PDF" value={text} onChange={setText} placeholder="Paste text copied out of a PDF…" />
        <TextOutput label="Clean text" value={out} filename="clean.txt" />
      </Pair>
    </div>
  );
}
