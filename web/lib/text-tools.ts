/**
 * The logic behind the free text and data tools, kept free of React so it
 * can be tested on its own. Everything here runs in the visitor's browser;
 * nothing is sent anywhere.
 */

// ── tokens ───────────────────────────────────────────────────────────

/**
 * A token estimate. Real tokenizers differ by model; for English prose
 * about four characters per token is the usual rule of thumb, so this is
 * labelled an estimate everywhere it is shown.
 */
export function estimateTokens(text: string): number {
  if (!text.trim()) return 0;
  return Math.max(1, Math.round(text.length / 4));
}

export const CONTEXT_WINDOWS = [8_000, 32_000, 128_000, 200_000, 1_000_000];

export function formatTokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(n % 1_000_000 === 0 ? 0 : 1)}M`;
  if (n >= 1_000) return `${Math.round(n / 1_000)}k`;
  return String(n);
}

// ── counting ─────────────────────────────────────────────────────────

export type TextStats = {
  words: number;
  characters: number;
  charactersNoSpaces: number;
  sentences: number;
  paragraphs: number;
  readingMinutes: number;
  speakingMinutes: number;
};

export function textStats(text: string): TextStats {
  const words = text.match(/[\p{L}\p{N}][\p{L}\p{N}'’-]*/gu)?.length ?? 0;
  const sentences = text.trim() ? (text.match(/[^.!?…]+(?:[.!?…]+|$)/g) ?? []).filter((s) => /\p{L}/u.test(s)).length : 0;
  const paragraphs = text.split(/\n\s*\n/).filter((p) => p.trim()).length;
  return {
    words,
    characters: [...text].length,
    charactersNoSpaces: [...text.replace(/\s/g, "")].length,
    sentences,
    paragraphs,
    readingMinutes: words / 238,
    speakingMinutes: words / 150,
  };
}

export function formatMinutes(minutes: number): string {
  if (minutes <= 0) return "0 sec";
  if (minutes < 1) return `${Math.max(1, Math.round(minutes * 60))} sec`;
  const whole = Math.floor(minutes);
  const seconds = Math.round((minutes - whole) * 60);
  return seconds ? `${whole} min ${seconds} sec` : `${whole} min`;
}

// ── case ─────────────────────────────────────────────────────────────

export type CaseMode = "upper" | "lower" | "title" | "sentence" | "camel" | "snake" | "kebab";

const SMALL_WORDS = new Set(["a", "an", "and", "as", "at", "but", "by", "for", "in", "nor", "of", "on", "or", "the", "to", "up", "via", "vs"]);

function words(text: string): string[] {
  return text
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .split(/[^\p{L}\p{N}]+/u)
    .filter(Boolean);
}

export function convertCase(text: string, mode: CaseMode): string {
  switch (mode) {
    case "upper":
      return text.toUpperCase();
    case "lower":
      return text.toLowerCase();
    case "title":
      return text
        .toLowerCase()
        .replace(/[\p{L}\p{N}][\p{L}\p{N}'’]*/gu, (word, offset: number) =>
          offset > 0 && SMALL_WORDS.has(word) ? word : word[0].toUpperCase() + word.slice(1),
        );
    case "sentence":
      return text.toLowerCase().replace(/(^\s*|[.!?]\s+)(\p{L})/gu, (_m, lead: string, letter: string) => lead + letter.toUpperCase());
    case "camel":
      return text
        .split("\n")
        .map((line) =>
          words(line)
            .map((w, i) => (i === 0 ? w.toLowerCase() : w[0].toUpperCase() + w.slice(1).toLowerCase()))
            .join(""),
        )
        .join("\n");
    case "snake":
      return text
        .split("\n")
        .map((line) => words(line).map((w) => w.toLowerCase()).join("_"))
        .join("\n");
    case "kebab":
      return text
        .split("\n")
        .map((line) => words(line).map((w) => w.toLowerCase()).join("-"))
        .join("\n");
  }
}

// ── lines ────────────────────────────────────────────────────────────

export function removeDuplicateLines(
  text: string,
  options: { ignoreCase: boolean; trim: boolean; dropEmpty: boolean },
): { text: string; removed: number } {
  const seen = new Set<string>();
  const kept: string[] = [];
  let removed = 0;
  for (const line of text.split("\n")) {
    if (options.dropEmpty && !line.trim()) {
      removed += 1;
      continue;
    }
    let key = options.trim ? line.trim().replace(/\s+/g, " ") : line;
    if (options.ignoreCase) key = key.toLowerCase();
    if (seen.has(key)) {
      removed += 1;
      continue;
    }
    seen.add(key);
    kept.push(line);
  }
  return { text: kept.join("\n"), removed };
}

export type SortMode = "alpha" | "natural" | "length" | "reverse" | "shuffle";

export function sortLines(
  text: string,
  mode: SortMode,
  options: { descending: boolean; dropEmpty: boolean },
  random: () => number = Math.random,
): string {
  let lines = text.split("\n");
  if (options.dropEmpty) lines = lines.filter((line) => line.trim());
  if (mode === "reverse") return lines.reverse().join("\n");
  if (mode === "shuffle") {
    for (let i = lines.length - 1; i > 0; i -= 1) {
      const j = Math.floor(random() * (i + 1));
      [lines[i], lines[j]] = [lines[j], lines[i]];
    }
    return lines.join("\n");
  }
  const collator = new Intl.Collator(undefined, { numeric: mode === "natural", sensitivity: "base" });
  const compare =
    mode === "length"
      ? (a: string, b: string) => a.length - b.length || collator.compare(a, b)
      : (a: string, b: string) => collator.compare(a, b);
  lines.sort(compare);
  if (options.descending) lines.reverse();
  return lines.join("\n");
}

// ── find and replace ─────────────────────────────────────────────────

export function findAndReplace(
  text: string,
  find: string,
  replacement: string,
  options: { regex: boolean; caseSensitive: boolean; wholeWord: boolean },
): { text: string; count: number; error?: string } {
  if (!find) return { text, count: 0 };
  let source = options.regex ? find : find.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  if (options.wholeWord) source = `\\b(?:${source})\\b`;
  let pattern: RegExp;
  try {
    pattern = new RegExp(source, options.caseSensitive ? "gu" : "giu");
  } catch (error) {
    const message = (error as Error).message.replace(/^Invalid regular expression: /, "").replace(/^\/.*\/[a-z]*: /s, "");
    return { text, count: 0, error: message };
  }
  const count = text.match(pattern)?.length ?? 0;
  // In plain mode a "$" in the replacement means a dollar sign, not a group.
  const safe = options.regex ? replacement : replacement.replace(/\$/g, "$$$$");
  return { text: text.replace(pattern, safe), count };
}

// ── diff ─────────────────────────────────────────────────────────────

export type DiffLine = { kind: "same" | "added" | "removed"; text: string };

/** A line diff by longest common subsequence. */
export function diffLines(before: string, after: string, limit = 4000): DiffLine[] | { error: string } {
  const a = before.split("\n");
  const b = after.split("\n");
  if (a.length > limit || b.length > limit) {
    return { error: `Each side can have up to ${limit.toLocaleString()} lines.` };
  }
  // Trim the shared start and end first: most real edits are local.
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start += 1;
  let endA = a.length;
  let endB = b.length;
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
    endA -= 1;
    endB -= 1;
  }
  const midA = a.slice(start, endA);
  const midB = b.slice(start, endB);
  const n = midA.length;
  const m = midB.length;
  const table = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
  for (let i = n - 1; i >= 0; i -= 1) {
    for (let j = m - 1; j >= 0; j -= 1) {
      table[i][j] = midA[i] === midB[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
    }
  }
  const out: DiffLine[] = a.slice(0, start).map((text) => ({ kind: "same" as const, text }));
  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (midA[i] === midB[j]) {
      out.push({ kind: "same", text: midA[i] });
      i += 1;
      j += 1;
    } else if (table[i + 1][j] >= table[i][j + 1]) {
      out.push({ kind: "removed", text: midA[i] });
      i += 1;
    } else {
      out.push({ kind: "added", text: midB[j] });
      j += 1;
    }
  }
  while (i < n) out.push({ kind: "removed", text: midA[i++] });
  while (j < m) out.push({ kind: "added", text: midB[j++] });
  return out.concat(a.slice(endA).map((text) => ({ kind: "same" as const, text })));
}

// ── PDF-pasted text ──────────────────────────────────────────────────

export function cleanPdfText(
  text: string,
  options: { joinLines: boolean; dehyphenate: boolean; dropPageNumbers: boolean },
): string {
  let lines = text.replace(/\r\n?/g, "\n").replace(/­/g, "").split("\n");
  if (options.dropPageNumbers) {
    lines = lines.filter((line) => !/^\s*(?:page\s+)?\d{1,4}(?:\s*(?:of|\/)\s*\d{1,4})?\s*$/i.test(line));
  }
  let joined = lines.join("\n");
  if (options.dehyphenate) joined = joined.replace(/(\p{L})-\n(\p{Ll})/gu, "$1$2");
  if (options.joinLines) {
    joined = joined
      .split(/\n\s*\n/)
      .map((paragraph) => paragraph.replace(/\s*\n\s*/g, " ").trim())
      .filter(Boolean)
      .join("\n\n");
  }
  return joined.replace(/[ \t]{2,}/g, " ").trim();
}

// ── splitting for context windows ────────────────────────────────────

/** Split at paragraph, then sentence, then word boundaries to fit a budget. */
export function splitForContext(text: string, maxTokens: number): string[] {
  const budget = Math.max(50, maxTokens);
  const pieces: string[] = [];
  for (const paragraph of text.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean)) {
    if (estimateTokens(paragraph) <= budget) {
      pieces.push(paragraph);
      continue;
    }
    for (const sentence of paragraph.match(/[^.!?]+[.!?]*\s*/g) ?? [paragraph]) {
      if (estimateTokens(sentence) <= budget) {
        pieces.push(sentence.trim());
        continue;
      }
      let current = "";
      for (const word of sentence.split(/\s+/)) {
        if (current && estimateTokens(`${current} ${word}`) > budget) {
          pieces.push(current);
          current = word;
        } else {
          current = current ? `${current} ${word}` : word;
        }
      }
      if (current) pieces.push(current);
    }
  }
  const chunks: string[] = [];
  let current = "";
  for (const piece of pieces) {
    const candidate = current ? `${current}\n\n${piece}` : piece;
    if (current && estimateTokens(candidate) > budget) {
      chunks.push(current);
      current = piece;
    } else {
      current = candidate;
    }
  }
  if (current) chunks.push(current);
  return chunks;
}

// ── CSV ──────────────────────────────────────────────────────────────

export function detectDelimiter(text: string): string {
  const sample = text.split("\n").slice(0, 10).join("\n");
  const counts = [",", "\t", ";", "|"].map((d) => [d, sample.split(d).length - 1] as const);
  counts.sort((x, y) => y[1] - x[1]);
  return counts[0][1] > 0 ? counts[0][0] : ",";
}

/** RFC 4180 CSV: quoted fields, doubled quotes, newlines inside quotes. */
export function parseCsv(text: string, delimiter = detectDelimiter(text)): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i += 1;
        } else {
          quoted = false;
        }
      } else {
        field += ch;
      }
    } else if (ch === '"' && field === "") {
      quoted = true;
    } else if (ch === delimiter) {
      row.push(field);
      field = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i += 1;
      row.push(field);
      rows.push(row);
      row = [];
      field = "";
    } else {
      field += ch;
    }
  }
  if (field !== "" || row.length) {
    row.push(field);
    rows.push(row);
  }
  return rows.filter((r) => r.some((cell) => cell.trim() !== ""));
}

const NUMERIC = /^[-+]?[$€£¥]?\s?\d[\d,]*(\.\d+)?%?$|^[-+]?\.\d+%?$/;

export function toMarkdownTable(rows: string[][], hasHeader: boolean): string {
  if (!rows.length) return "";
  const width = Math.max(...rows.map((r) => r.length));
  const padded = rows.map((r) => [...r, ...Array(width - r.length).fill("")]);
  const header = hasHeader ? padded[0] : padded[0].map((_, i) => `Column ${i + 1}`);
  const body = hasHeader ? padded.slice(1) : padded;
  const numeric = header.map((_, col) => {
    const values = body.map((r) => r[col].trim()).filter(Boolean);
    return values.length > 0 && values.every((v) => NUMERIC.test(v));
  });
  const cell = (value: string) => value.trim().replace(/\|/g, "\\|").replace(/\r?\n/g, "<br>");
  const line = (cells: string[]) => `| ${cells.map(cell).join(" | ")} |`;
  const rule = `| ${numeric.map((isNumber) => (isNumber ? "---:" : "---")).join(" | ")} |`;
  return [line(header), rule, ...body.map(line)].join("\n");
}

export function csvToJson(rows: string[][], inferTypes: boolean): string {
  if (!rows.length) return "[]";
  const [header, ...body] = rows;
  const keys = header.map((key, i) => key.trim() || `column_${i + 1}`);
  const convert = (value: string): unknown => {
    if (!inferTypes) return value;
    const trimmed = value.trim();
    if (trimmed === "") return null;
    if (/^(true|false)$/i.test(trimmed)) return trimmed.toLowerCase() === "true";
    if (/^-?(0|[1-9]\d*)(\.\d+)?([eE][-+]?\d+)?$/.test(trimmed)) return Number(trimmed);
    return value;
  };
  return JSON.stringify(
    body.map((row) => Object.fromEntries(keys.map((key, i) => [key, convert(row[i] ?? "")]))),
    null,
    2,
  );
}

export function jsonToCsv(json: string): { csv: string; error?: string } {
  let data: unknown;
  try {
    data = JSON.parse(json);
  } catch (error) {
    return { csv: "", error: describeJsonError(json, error as Error) };
  }
  const records = Array.isArray(data) ? data : [data];
  if (!records.every((r) => r !== null && typeof r === "object" && !Array.isArray(r))) {
    return { csv: "", error: "Expected an object, or an array of objects." };
  }
  const keys: string[] = [];
  for (const record of records as Record<string, unknown>[]) {
    for (const key of Object.keys(record)) if (!keys.includes(key)) keys.push(key);
  }
  const quote = (value: unknown) => {
    const text = value === null || value === undefined ? "" : typeof value === "object" ? JSON.stringify(value) : String(value);
    return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  const lines = [keys.map(quote).join(","), ...(records as Record<string, unknown>[]).map((r) => keys.map((k) => quote(r[k])).join(","))];
  return { csv: lines.join("\n") };
}

// ── JSON ─────────────────────────────────────────────────────────────

export function describeJsonError(text: string, error: Error): string {
  const offset = jsonErrorOffset(text);
  const reason = error.message
    .replace(/\s*\(line \d+ column \d+\)/, "")
    .replace(/ in JSON at position \d+.*$/, "")
    .replace(/, ".*" is not valid JSON$/s, "")
    .replace(/^Unexpected token '(.)', .*$/s, "Unexpected '$1'");
  if (offset === null) return reason;
  const before = text.slice(0, offset).split("\n");
  return `${reason} (line ${before.length}, column ${before[before.length - 1].length + 1})`;
}

/**
 * Where JSON first goes wrong. Browsers no longer agree on whether a parse
 * error carries a position, so this walks the text itself.
 */
export function jsonErrorOffset(text: string): number | null {
  let i = 0;
  const ws = () => {
    while (i < text.length && " \t\n\r".includes(text[i])) i += 1;
  };
  const fail = (): never => {
    throw i;
  };
  const literal = (word: string) => {
    if (text.startsWith(word, i)) i += word.length;
    else fail();
  };
  const string = () => {
    i += 1;
    while (i < text.length && text[i] !== '"') {
      if (text[i] === "\\") {
        i += 1;
        if (!'"\\/bfnrtu'.includes(text[i] ?? "")) fail();
        if (text[i] === "u") {
          if (!/^[0-9a-fA-F]{4}$/.test(text.slice(i + 1, i + 5))) fail();
          i += 4;
        }
      } else if (text.charCodeAt(i) < 0x20) {
        fail();
      }
      i += 1;
    }
    if (text[i] !== '"') fail();
    i += 1;
  };
  const number = () => {
    const match = /^-?(0|[1-9]\d*)(\.\d+)?([eE][-+]?\d+)?/.exec(text.slice(i));
    if (!match) fail();
    i += (match as RegExpExecArray)[0].length;
  };
  const value = (): void => {
    ws();
    const ch = text[i];
    if (ch === "{") {
      i += 1;
      ws();
      if (text[i] === "}") {
        i += 1;
        return;
      }
      for (;;) {
        ws();
        if (text[i] !== '"') fail();
        string();
        ws();
        if (text[i] !== ":") fail();
        i += 1;
        value();
        ws();
        if (text[i] === ",") i += 1;
        else if (text[i] === "}") {
          i += 1;
          return;
        } else fail();
      }
    } else if (ch === "[") {
      i += 1;
      ws();
      if (text[i] === "]") {
        i += 1;
        return;
      }
      for (;;) {
        value();
        ws();
        if (text[i] === ",") i += 1;
        else if (text[i] === "]") {
          i += 1;
          return;
        } else fail();
      }
    } else if (ch === '"') string();
    else if (ch === "t") literal("true");
    else if (ch === "f") literal("false");
    else if (ch === "n") literal("null");
    else number();
  };
  try {
    value();
    ws();
    return i < text.length ? i : null;
  } catch (at) {
    return typeof at === "number" ? at : null;
  }
}

export function formatJson(
  text: string,
  mode: "pretty" | "minify",
  options: { indent: number | "\t"; sortKeys: boolean },
): { text: string; error?: string } {
  if (!text.trim()) return { text: "" };
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch (error) {
    return { text: "", error: describeJsonError(text, error as Error) };
  }
  if (options.sortKeys) data = sortKeysDeep(data);
  return { text: mode === "minify" ? JSON.stringify(data) : JSON.stringify(data, null, options.indent) };
}

function sortKeysDeep(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sortKeysDeep);
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.keys(value as Record<string, unknown>)
        .sort()
        .map((key) => [key, sortKeysDeep((value as Record<string, unknown>)[key])]),
    );
  }
  return value;
}
