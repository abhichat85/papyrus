/**
 * Share-card payload encoding.
 *
 * A share link carries the excerpt *inside the URL* — gzipped and
 * base64url'd — rather than pointing at a stored record. That is a
 * deliberate choice, not a shortcut: Papyrus's claim is that your
 * documents never leave your control, and a share feature that quietly
 * persisted a copy of everyone's excerpts would undercut it. Links never
 * expire, cost nothing to keep, and there is no database to leak.
 *
 * The cost is a size budget, enforced below.
 */

export type SharePayload = {
  /** filename */
  n: string;
  /** papyrus format id */
  f: string;
  /** document title */
  t?: string;
  /** one-sentence headline */
  h: string;
  /** naive extraction excerpt */
  b: string[];
  /** papyrus markdown excerpt */
  a: string[];
  /** recovered counts: [headings, tables, cells, listItems, pages, headersRemoved] */
  r: number[];
};

export const MAX_TOKEN_LENGTH = 1600;

const BEFORE_LINES = 12;
const AFTER_LINES = 16;
const LINE_WIDTH = 72;
/** The file name's ceiling; buildPayload's `filename.slice(0, 60)` below must match. */
const NAME_LENGTH = 60;
const TITLE_LENGTH = 80;
const HEADLINE_LENGTH = 180;

function clip(line: string): string {
  return line.length > LINE_WIDTH ? `${line.slice(0, LINE_WIDTH - 1)}…` : line;
}

function compact(lines: string[], count: number): string[] {
  return lines
    .filter((line, index, all) => line.trim() || (index > 0 && all[index - 1].trim()))
    .slice(0, count)
    .map(clip);
}

/**
 * Pick the part of the document worth showing.
 *
 * The first N lines are almost always a title and an opening paragraph —
 * the part that survives naive extraction perfectly well, and therefore
 * the part that proves nothing. If Papyrus recovered a table, that is the
 * interesting region, so the excerpt starts at the heading above it.
 */
function excerptAfter(markdown: string, count: number): { lines: string[]; anchor: string | null } {
  const all = markdown.split("\n");
  const tableAt = all.findIndex((line) => line.trimStart().startsWith("|"));
  if (tableAt === -1) {
    return { lines: compact(all, count), anchor: null };
  }

  // Walk back to the nearest heading so the table arrives with its context.
  let start = tableAt;
  let anchor: string | null = null;
  for (let index = tableAt - 1; index >= 0 && tableAt - index < 6; index -= 1) {
    if (all[index].trimStart().startsWith("#")) {
      start = index;
      anchor = all[index].replace(/^#+\s*/, "").trim();
      break;
    }
  }
  return { lines: compact(all.slice(start), count), anchor };
}

/**
 * Show the same region of the naive extraction — which is where the loss
 * becomes visible, because the table simply is not there.
 */
function excerptBefore(baseline: string, anchor: string | null, count: number): string[] {
  const all = baseline.split("\n");
  if (anchor) {
    const at = all.findIndex((line) => line.trim().toLowerCase() === anchor.toLowerCase());
    if (at !== -1) return compact(all.slice(at), count);
  }
  return compact(all, count);
}

/** Build the payload from a comparison response. */
export function buildPayload(input: {
  filename: string;
  format: string;
  title?: string | null;
  headline: string;
  baseline: string;
  markdown: string;
  recovered: Record<string, number>;
}): SharePayload {
  // Skip the frontmatter block — it is provenance, not the argument.
  const body = input.markdown.startsWith("---\n")
    ? input.markdown.split("---").slice(2).join("---").trimStart()
    : input.markdown;

  const after = excerptAfter(body, AFTER_LINES);

  return {
    // Written out, not NAME_LENGTH: scripts/claims_check.py reads this 60 for /privacy's "first 60 characters".
    n: input.filename.slice(0, 60),
    f: input.format,
    t: (input.title ?? "").slice(0, TITLE_LENGTH) || undefined,
    h: input.headline.slice(0, HEADLINE_LENGTH),
    b: excerptBefore(input.baseline, after.anchor, BEFORE_LINES),
    a: after.lines,
    r: [
      input.recovered.headings ?? 0,
      input.recovered.tables ?? 0,
      input.recovered.table_cells ?? 0,
      input.recovered.list_items ?? 0,
      input.recovered.pages ?? 0,
      input.recovered.running_headers_removed ?? 0,
    ],
  };
}

export const RECOVERED_LABELS = [
  "headings",
  "tables",
  "cells",
  "list items",
  "pages",
  "headers dropped",
] as const;

const isText = (value: unknown, max: number): value is string => typeof value === "string" && value.length <= max;
const isLines = (value: unknown, count: number): value is string[] =>
  Array.isArray(value) && value.length <= count && value.every((line) => isText(line, LINE_WIDTH));

/**
 * The payload, checked field by field, or null. Used on the way in
 * (POST /api/share) and on the way out (/s/<token>), so a card with a
 * missing or wrong-typed field is refused rather than rendered. The
 * ceilings are buildPayload's own, so a hand-made card can hold no more
 * than one the site makes. Only the known fields are kept.
 */
export function parseSharePayload(value: unknown): SharePayload | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const v = value as Record<string, unknown>;
  if (!isText(v.n, NAME_LENGTH) || !v.n.trim()) return null;
  if (!isText(v.f, 32) || !/^[\w.+-]+$/.test(v.f)) return null;
  if (v.t !== undefined && v.t !== null && !isText(v.t, TITLE_LENGTH)) return null;
  if (!isText(v.h, HEADLINE_LENGTH)) return null;
  if (!isLines(v.b, BEFORE_LINES) || !isLines(v.a, AFTER_LINES)) return null;
  const r = v.r;
  if (
    !Array.isArray(r) ||
    r.length !== RECOVERED_LABELS.length ||
    !r.every((count) => typeof count === "number" && Number.isInteger(count) && count >= 0 && count <= 1e9)
  ) {
    return null;
  }
  return {
    n: v.n,
    f: v.f,
    ...(typeof v.t === "string" && v.t ? { t: v.t } : {}),
    h: v.h,
    b: [...v.b],
    a: [...v.a],
    r: [...(r as number[])],
  };
}
