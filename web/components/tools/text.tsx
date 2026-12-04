"use client";

import { useMemo, useState } from "react";
import {
  convertCase,
  diffLines,
  findAndReplace,
  formatMinutes,
  removeDuplicateLines,
  sortLines,
  textStats,
  type CaseMode,
  type SortMode,
} from "@/lib/text-tools";
import { Check, Choice, Notice, Options, OutputActions, Pair, Stats, TextInput, TextOutput } from "./kit";

export function WordCounter() {
  const [text, setText] = useState("");
  const stats = textStats(text);
  return (
    <div className="tool-body">
      <TextInput label="Text" value={text} onChange={setText} placeholder="Type or paste text…" rows={14} />
      <Stats
        items={[
          { label: "Words", value: stats.words.toLocaleString() },
          { label: "Characters", value: stats.characters.toLocaleString() },
          { label: "Without spaces", value: stats.charactersNoSpaces.toLocaleString() },
          { label: "Sentences", value: stats.sentences.toLocaleString() },
          { label: "Paragraphs", value: stats.paragraphs.toLocaleString() },
          { label: "Reading time", value: formatMinutes(stats.readingMinutes) },
          { label: "Speaking time", value: formatMinutes(stats.speakingMinutes) },
        ]}
      />
      <p className="tool-footnote">Reading time at 238 words a minute, speaking time at 150.</p>
    </div>
  );
}

const CASES: { value: CaseMode; label: string }[] = [
  { value: "sentence", label: "Sentence" },
  { value: "title", label: "Title" },
  { value: "upper", label: "UPPER" },
  { value: "lower", label: "lower" },
  { value: "camel", label: "camelCase" },
  { value: "snake", label: "snake_case" },
  { value: "kebab", label: "kebab-case" },
];

export function CaseConverter() {
  const [text, setText] = useState("");
  const [mode, setMode] = useState<CaseMode>("title");
  return (
    <div className="tool-body">
      <Options>
        <Choice label="Convert to" value={mode} options={CASES} onChange={setMode} />
      </Options>
      <Pair>
        <TextInput label="Text" value={text} onChange={setText} placeholder="Type or paste text…" />
        <TextOutput label="Converted" value={convertCase(text, mode)} filename="converted.txt" />
      </Pair>
    </div>
  );
}

export function RemoveDuplicateLines() {
  const [text, setText] = useState("");
  const [ignoreCase, setIgnoreCase] = useState(false);
  const [trim, setTrim] = useState(true);
  const [dropEmpty, setDropEmpty] = useState(false);
  const result = useMemo(() => removeDuplicateLines(text, { ignoreCase, trim, dropEmpty }), [text, ignoreCase, trim, dropEmpty]);
  return (
    <div className="tool-body">
      <Options>
        <Check label="Ignore case" checked={ignoreCase} onChange={setIgnoreCase} />
        <Check label="Ignore extra spaces" checked={trim} onChange={setTrim} />
        <Check label="Remove empty lines" checked={dropEmpty} onChange={setDropEmpty} />
      </Options>
      <Pair>
        <TextInput label="Lines" value={text} onChange={setText} placeholder="One item per line…" />
        <TextOutput label="Unique lines" value={text ? result.text : ""} filename="unique.txt" />
      </Pair>
      {text && <Notice>{result.removed === 1 ? "1 line removed." : `${result.removed.toLocaleString()} lines removed.`}</Notice>}
    </div>
  );
}

const SORTS: { value: SortMode; label: string }[] = [
  { value: "alpha", label: "A–Z" },
  { value: "natural", label: "Natural (2 before 10)" },
  { value: "length", label: "Length" },
  { value: "reverse", label: "Reverse order" },
  { value: "shuffle", label: "Shuffle" },
];

export function SortLines() {
  const [text, setText] = useState("");
  const [mode, setMode] = useState<SortMode>("natural");
  const [descending, setDescending] = useState(false);
  const [dropEmpty, setDropEmpty] = useState(true);
  const [seed, setSeed] = useState(0);
  // `seed` re-runs a shuffle on demand.
  const out = useMemo(
    () => (text ? sortLines(text, mode, { descending, dropEmpty }) : ""),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [text, mode, descending, dropEmpty, seed],
  );
  return (
    <div className="tool-body">
      <Options>
        <Choice label="Sort" value={mode} options={SORTS} onChange={setMode} />
        {(mode === "alpha" || mode === "natural" || mode === "length") && (
          <Check label="Descending" checked={descending} onChange={setDescending} />
        )}
        <Check label="Remove empty lines" checked={dropEmpty} onChange={setDropEmpty} />
        {mode === "shuffle" && (
          <button type="button" className="btn btn--ghost btn--small" onClick={() => setSeed((n) => n + 1)}>
            Shuffle again
          </button>
        )}
      </Options>
      <Pair>
        <TextInput label="Lines" value={text} onChange={setText} placeholder="One item per line…" />
        <TextOutput label="Sorted" value={out} filename="sorted.txt" />
      </Pair>
    </div>
  );
}

export function FindAndReplace() {
  const [text, setText] = useState("");
  const [find, setFind] = useState("");
  const [replacement, setReplacement] = useState("");
  const [regex, setRegex] = useState(false);
  const [caseSensitive, setCaseSensitive] = useState(false);
  const [wholeWord, setWholeWord] = useState(false);
  const result = findAndReplace(text, find, replacement, { regex, caseSensitive, wholeWord });
  return (
    <div className="tool-body">
      <div className="tool-inline-fields">
        <label className="tool-field">
          <span className="tool-label">Find</span>
          <input className="tool-input" value={find} onChange={(event) => setFind(event.target.value)} spellCheck={false} />
        </label>
        <label className="tool-field">
          <span className="tool-label">Replace with</span>
          <input
            className="tool-input"
            value={replacement}
            onChange={(event) => setReplacement(event.target.value)}
            spellCheck={false}
            placeholder={regex ? "Use $1, $2 for groups" : ""}
          />
        </label>
      </div>
      <Options>
        <Check label="Regular expression" checked={regex} onChange={setRegex} />
        <Check label="Match case" checked={caseSensitive} onChange={setCaseSensitive} />
        <Check label="Whole words" checked={wholeWord} onChange={setWholeWord} />
      </Options>
      {result.error ? (
        <Notice tone="error">That pattern does not work: {result.error}</Notice>
      ) : (
        find && <Notice>{result.count === 1 ? "1 match." : `${result.count.toLocaleString()} matches.`}</Notice>
      )}
      <Pair>
        <TextInput label="Text" value={text} onChange={setText} placeholder="Paste text…" />
        <TextOutput label="Result" value={text ? result.text : ""} filename="replaced.txt" />
      </Pair>
    </div>
  );
}

export function TextDiff() {
  const [before, setBefore] = useState("");
  const [after, setAfter] = useState("");
  const diff = useMemo(() => (before || after ? diffLines(before, after) : []), [before, after]);
  const error = !Array.isArray(diff) ? diff.error : null;
  const lines = Array.isArray(diff) ? diff : [];
  const added = lines.filter((l) => l.kind === "added").length;
  const removed = lines.filter((l) => l.kind === "removed").length;
  const patch = lines.map((l) => `${l.kind === "added" ? "+" : l.kind === "removed" ? "-" : " "} ${l.text}`).join("\n");
  return (
    <div className="tool-body">
      <Pair>
        <TextInput label="Before" value={before} onChange={setBefore} placeholder="The original text…" rows={10} />
        <TextInput label="After" value={after} onChange={setAfter} placeholder="The changed text…" rows={10} />
      </Pair>
      {error && <Notice tone="error">{error}</Notice>}
      {lines.length > 0 && (
        <div className="tool-field">
          <div className="tool-output-head">
            <span className="tool-label">
              {added === 0 && removed === 0 ? "No differences" : `${added} added · ${removed} removed`}
            </span>
            <OutputActions value={patch} filename="changes.diff" />
          </div>
          <ol className="tool-diff">
            {lines.map((line, index) => (
              <li key={index} data-kind={line.kind}>
                <span className="tool-diff-mark" aria-label={line.kind}>
                  {line.kind === "added" ? "+" : line.kind === "removed" ? "−" : ""}
                </span>
                <span>{line.text || " "}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
