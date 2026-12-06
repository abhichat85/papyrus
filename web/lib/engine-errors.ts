/**
 * Plain sentences for the engine's parse errors.
 *
 * A parser that cannot open a file raises "Could not open PDF: <the
 * library's own exception text>". The first half is for people; the second
 * ("Failed to open stream", "File is not a zip file") is for a traceback.
 * The site shows the sentence and keeps the engine's `code` untouched, so
 * scripts and analytics still see exactly what the engine said.
 */

const FRIENDLY: [RegExp, string][] = [
  [/^Could not open PDF\b/i, "This PDF could not be opened. It may be damaged or password-protected."],
  [/^Could not open Word document\b/i, "This Word document could not be opened. It may be damaged."],
  [/^Could not open presentation\b/i, "This presentation could not be opened. It may be damaged."],
  [/^Could not open workbook\b/i, "This spreadsheet could not be opened. It may be damaged."],
  [/^Could not open EPUB\b/i, "This EPUB could not be opened. It may be damaged."],
  [/^Could not open archive\b/i, "This archive could not be opened. It may be damaged."],
  [/^Could not parse email\b/i, "This email could not be read. It may be damaged."],
  [/^Could not read notebook\b/i, "This notebook could not be read. It may be damaged."],
  [/^Malformed delimited data\b/i, "The rows in this file could not be read. It may not be valid CSV or TSV."],
];

/** The message to show for an engine error; anything already plain passes through. */
export function friendlyError(code: string | undefined, message: string): string {
  for (const [pattern, text] of FRIENDLY) if (pattern.test(message)) return text;
  // Any other parse error in the "Summary: library detail" shape keeps its summary only.
  if (code === "parse_error") {
    const summary = /^([^:\n]{3,100}):\s/.exec(message)?.[1];
    if (summary) return `${summary.replace(/[.\s]+$/, "")}.`;
  }
  return message;
}
