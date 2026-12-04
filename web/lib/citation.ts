/**
 * APA 7 and MLA 9 references for the three source types people cite most:
 * a journal article, a book and a web page. Output marks italics with
 * Markdown asterisks; `plain` strips them for pasting into a plain box.
 */

export type SourceType = "article" | "book" | "webpage";
export type Style = "apa" | "mla";

export type Source = {
  type: SourceType;
  /** One per line, "Last, First Middle" (or a single organisation name). */
  authors: string;
  year: string;
  title: string;
  /** Journal name or website name. */
  container: string;
  volume: string;
  issue: string;
  pages: string;
  publisher: string;
  url: string;
};

type Name = { last: string; first: string };

function names(authors: string): Name[] {
  return authors
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [last, first = ""] = line.split(",").map((part) => part.trim());
      return { last, first };
    });
}

function initials(first: string): string {
  return first
    .split(/\s+/)
    .filter(Boolean)
    .map((part) =>
      part
        .split("-")
        .map((piece) => `${piece[0].toUpperCase()}.`)
        .join("-"),
    )
    .join(" ");
}

function apaAuthors(list: Name[]): string {
  const formatted = list.map((n) => (n.first ? `${n.last}, ${initials(n.first)}` : n.last));
  if (formatted.length === 0) return "";
  if (formatted.length === 1) return formatted[0];
  if (formatted.length === 2) return `${formatted[0]}, & ${formatted[1]}`;
  if (formatted.length <= 20) return `${formatted.slice(0, -1).join(", ")}, & ${formatted[formatted.length - 1]}`;
  // APA 7: the first 19, an ellipsis, then the last author.
  return `${formatted.slice(0, 19).join(", ")}, . . . ${formatted[formatted.length - 1]}`;
}

function mlaAuthors(list: Name[]): string {
  if (list.length === 0) return "";
  const lead = list[0].first ? `${list[0].last}, ${list[0].first}` : list[0].last;
  if (list.length === 1) return lead;
  if (list.length === 2) return `${lead}, and ${[list[1].first, list[1].last].filter(Boolean).join(" ")}`;
  return `${lead}, et al`;
}

/** End a part with exactly one period, without doubling one already there. */
function sentence(text: string): string {
  const t = text.trim();
  if (!t) return "";
  return /[.?!]$/.test(t) ? t : `${t}.`;
}

/** An italic title followed by its period, which stays upright. */
function italicTitle(text: string): string {
  const t = text.trim();
  if (!t) return "";
  return /[.?!]$/.test(t) ? `*${t}*` : `*${t}*.`;
}

function pageRange(pages: string): string {
  return pages.trim().replace(/\s*[-–]\s*/, "–");
}

export function formatCitation(source: Source, style: Style): string {
  const list = names(source.authors);
  const year = source.year.trim();
  const title = source.title.trim();
  const container = source.container.trim();
  const url = source.url.trim();
  const pages = pageRange(source.pages);

  if (style === "apa") {
    const who = apaAuthors(list);
    const when = `(${year || "n.d."}).`;
    const head = who ? `${sentence(who)} ${when}` : null;
    let body: string[];
    if (source.type === "article") {
      let journal = container ? `*${container}*` : "";
      if (source.volume.trim()) journal += `, *${source.volume.trim()}*`;
      if (source.issue.trim()) journal += `(${source.issue.trim()})`;
      if (pages) journal += `, ${pages}`;
      body = [sentence(title), journal ? sentence(journal) : ""];
    } else if (source.type === "book") {
      body = [italicTitle(title), sentence(source.publisher)];
    } else {
      body = [italicTitle(title), sentence(container)];
    }
    // With no author, APA moves the title into the author position.
    const parts = head ? [head, ...body] : [body[0], when, ...body.slice(1)];
    return [...parts, url].filter(Boolean).join(" ");
  }

  const who = mlaAuthors(list);
  const parts: string[] = [];
  if (who) parts.push(sentence(who));
  if (source.type === "book") {
    if (title) parts.push(italicTitle(title));
    parts.push(sentence([source.publisher.trim(), year].filter(Boolean).join(", ")));
  } else {
    if (title) parts.push(`“${sentence(title)}”`);
    const details: string[] = [];
    if (container) details.push(`*${container}*`);
    if (source.type === "article") {
      if (source.volume.trim()) details.push(`vol. ${source.volume.trim()}`);
      if (source.issue.trim()) details.push(`no. ${source.issue.trim()}`);
    }
    if (year) details.push(year);
    if (source.type === "article" && pages) details.push(`${pages.includes("–") ? "pp." : "p."} ${pages}`);
    if (url) details.push(url.replace(/^https?:\/\//, ""));
    if (details.length) parts.push(sentence(details.join(", ")));
  }
  return parts.filter(Boolean).join(" ");
}

export function plain(citation: string): string {
  return citation.replace(/\*/g, "");
}
