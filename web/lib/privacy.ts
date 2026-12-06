/**
 * The words of /privacy and /terms, as data. The pages render these
 * sections and the tests read the same text, so a statement that drifts
 * from the code fails a test rather than waiting for someone to notice.
 * docs/privacy-evidence.md lists each privacy statement beside the code or
 * setting that proves it.
 */

import { HOSTED_FILE_LABEL, HOSTED_PDF_PAGES } from "./limits";
import { EVENTS, EVENT_NAMES, type EventName } from "./analytics";
import type { IconName } from "../components/Ico";
import { LINK_CACHE_HOURS } from "./server/convert-link";

export const LAST_UPDATED = "6 December 2026";

export type LegalSection = {
  id: string;
  rail: string;
  icon: IconName;
  title: string;
  paragraphs: string[];
  /** A list after the paragraphs: a lead and its text. */
  items?: { lead: string; text: string }[];
  after?: string[];
};

const EVENT_NOTES: Record<EventName, string> = {
  conversion_started: "a file began converting in the converter",
  conversion_completed: "a file finished converting",
  conversion_failed: "a file could not be converted",
  output_copied: "Markdown was copied out of the converter or a link page",
  output_downloaded: "a file's Markdown was downloaded",
  batch_started: "two or more files began converting together",
  batch_completed: "a batch of files finished converting",
  zip_downloaded: "a ZIP of results was downloaded",
  url_converted: "a public link was converted on its own page",
  share_created: "a before-and-after share link was built",
  tool_used: "a free tool was opened, once per page view",
  sponsor_clicked: "a sponsor link was followed",
  docs_viewed: "a documentation page was viewed, sent by the docs site",
  api_key_created: "an API key was created, recorded by the server when it is issued",
};

export const PROPERTY_NOTES: Record<string, string> = {
  format: "the detected file format, such as pdf",
  size: "a size band (under 100 KB, 100 KB to 1 MB, 1 to 5 MB, over 5 MB), never the exact size",
  duration: "how long the conversion took, in one of four bands (under 1 s, 1 to 5 s, 5 to 20 s, over 20 s)",
  outcome: "whether the conversion finished cleanly or with warnings",
  entry: "which page the converter was on: the home page, the convert page, or a format page",
  signed_in: "whether the visitor was signed in; the converter does not read sign-in, so it is always false",
  code: "the engine's error code, such as file_too_large",
  view: "which screen showed the result",
  source: "whether the copy came from the converter or a link page",
  kind: "what was downloaded: a Markdown file, all results as a ZIP, or the agent package",
  files: "how many files",
  failed: "how many of the files failed",
  slug: "which tool, such as merge-pdf",
  sponsor: "the sponsor's name",
  slot: "where on the site the sponsor link sat",
  page: "which documentation page, such as quickstart",
  plan: "which plan the key belongs to",
};

export const PRIVACY_SECTIONS: LegalSection[] = [
  {
    id: "short",
    rail: "In short",
    icon: "privacy",
    title: "What Papyrus Cloud keeps, and what it does not.",
    paragraphs: [
      "Papyrus Cloud converts the files you give it and does not keep them. This page lists the few things the site does record, and each statement names the code or setting that makes it true. The same list, with file names, is in docs/privacy-evidence.md in the repository.",
      "Papyrus Cloud is the website. Behind it, a Papyrus engine does the converting. There is no LLM anywhere in the conversion path, so your document is never sent to a language model.",
    ],
  },
  {
    id: "uploads",
    rail: "Uploads",
    icon: "upload",
    title: "Your uploads are held in memory, converted and discarded.",
    paragraphs: [
      "When you drop a file, the Papyrus Cloud server reads it into memory and passes it to the Papyrus engine, which converts it in memory and sends the result back. Then both let go of it. The engine has no database and the service it runs on has no disk volume, so uploads are never stored.",
      "One detail for the careful reader. The engine's web framework can buffer a large upload in the container's temporary scratch space while the file arrives. That space is not a volume, is not kept between requests, and goes when the container does.",
      "To keep the number of conversions per minute fair, the Papyrus Cloud server passes your network address to the engine. The engine counts it in its own memory and does not write it to its log. The Papyrus Cloud server also counts, in its own memory and for about a minute, how many of the links fetched for your network address failed.",
      "The Download all button and the agent package are built in your browser, from results already on your screen. Nothing is uploaded to make them.",
    ],
  },
  {
    id: "links",
    rail: "Public links",
    icon: "link",
    title: `A converted public link is cached for ${LINK_CACHE_HOURS} hours.`,
    paragraphs: [
      `When you put the site in front of a public link, Papyrus Cloud fetches that document and converts it. The converted result is cached for ${LINK_CACHE_HOURS} hours, keyed by the link, so a link shared widely converts once. Failures are never cached.`,
      `The converted result is treated as fresh for ${LINK_CACHE_HOURS} hours and served from the cache. The next request after that converts it again. A stale entry is not deleted at that moment: it may stay in the hosting provider's cache storage until the provider evicts it.`,
      "The address of a link you convert appears in Vercel's request logs, as any address does.",
      "This applies only to links. Uploaded files never pass through the link cache. The site refuses links to private addresses, so it cannot be used to fetch anything that is not on the public internet.",
    ],
  },
  {
    id: "share",
    rail: "Share links",
    icon: "share",
    title: "A share link carries its excerpt inside the address.",
    paragraphs: [
      "A share link holds a short excerpt of a conversion: the file name (first 60 characters), the format, the title, a one-line headline, and a few lines before and after. It is compressed into the link itself. We keep no database record or file copy of it.",
      "Because the link contains the excerpt, the excerpt appears in the hosting provider's (Vercel's) request logs when the link is created and again whenever it is opened, as any address does. The link does not expire, and we have no record to delete. Anyone who has the link can read the excerpt, so share it as you would share the text.",
    ],
  },
  {
    id: "analytics",
    rail: "Analytics",
    icon: "status",
    title: `Page views, plus ${EVENT_NAMES.length} counted events.`,
    paragraphs: [
      "The site counts page views with PostHog, on PostHog Cloud in the US. It sets no cookie and stores nothing in your browser, so it shows no cookie banner. Each page load gets a random id that lives only in the page's memory and is gone when you leave or reload, so two visits cannot be linked; every event is sent as anonymous, so PostHog builds no profile of you. The events go to the site's own domain, which passes them on to PostHog; no PostHog script is loaded, and nothing is recorded automatically: no clicks, no recordings, no surveys.",
      "A page view records only the path of the site's own page, such as /convert/pdf, with any query string or fragment removed: the address of a public link you convert is reduced to the pattern /[link], and a share link to /s/[token]. It carries no page title and no referrer. The site also tells browsers to send other sites, and its own next page view, only its domain as the referrer.",
      "Like any server, PostHog sees the network address a request comes from. Each event asks PostHog not to look up a location from it, and the site's PostHog project is set to discard the address instead of storing it with the events.",
      "On top of page views, the site sends the custom events below. Each event sent from a page records the same reduced page path and the properties listed, and nothing else: never a file name, never a web address you converted or its domain, never any of a file's content. api_key_created is sent by the server, with no page and a new random id each time.",
      "The events are about what was converted, how large it was and how it went, not who converted it. Durations and sizes are bands, never exact values.",
    ],
    items: EVENT_NAMES.map((name) => ({
      lead: name,
      text: `${EVENT_NOTES[name]}. Carries ${EVENTS[name]
        .map((property) => `${property} (${PROPERTY_NOTES[property]})`)
        .join("; ")}.`,
    })),
  },
  {
    id: "logs",
    rail: "Server logs",
    icon: "docs",
    title: "Log lines with numbers and codes, never file names or content.",
    paragraphs: [
      "For each upload, the Papyrus Cloud server writes one log line: the size in bytes, the engine's status code, and three timings in milliseconds (reading the upload, the engine's time, and relaying the answer). It never logs file names or content.",
      "The engine application writes one log line per request: the method, the path, the status code, the duration and a request ID. The ID is how we match a report from you to a line in the log. The line carries no file name, because the file name travels in the request body and not in the path. The server software in front of it also writes its own access line, which shows the address of the connecting proxy.",
      "The Papyrus Dev API writes the same request line, plus one line per call with the account number, the key's first 13 characters, the endpoint, the status code, the pages billed, the duration and the request ID, so we can answer questions about usage. It also logs an account number with the day's pages when a day's use is unusually high, and with the endpoint, status and pages when a usage record cannot be saved. These lines never carry an email, a file name or content, and they stay in Google Cloud Logging under its retention, also after an account is deleted.",
      "Vercel and Google Cloud, which host the site and the engine, keep their own infrastructure logs under their own policies.",
    ],
  },
  {
    id: "local",
    rail: "On your machine",
    icon: "local",
    title: "Run all of it yourself.",
    paragraphs: [
      "Papyrus Core is the open-source engine, and the site is in the same repository. With Docker installed, run docker compose up in the repository and open http://localhost:3473. Both the site and the engine then run on your machine, and no document leaves it.",
    ],
  },
  {
    id: "accounts",
    rail: "Papyrus Dev accounts",
    icon: "key",
    title: "Papyrus Dev accounts.",
    paragraphs: [
      "Papyrus Dev is in private beta, and you sign in with GitHub. If we invite you by email, your email and our note are on the invite list before you sign in; nothing else in this section is kept until you sign in. Your session is kept in an encrypted cookie in your browser, not in our database. A second, plain cookie, pd_hint, holds only the value 1 so the menu can say Dashboard instead of Sign in; it carries no identity, lasts 30 days, and is removed when you sign out.",
      "A Papyrus Dev account holds:",
    ],
    items: [
      { lead: "Email", text: "your GitHub account's verified primary email, to match your invite and to reach you about your account." },
      { lead: "Name and picture", text: "your GitHub display name, or your GitHub username if you have none, and the address of your GitHub profile picture, as GitHub shares them at sign-in." },
      { lead: "Sign-in identity", text: "that you signed in with GitHub, and your GitHub account ID. We do not keep GitHub's sign-in tokens." },
      { lead: "API keys, hashed", text: "a one-way hash of each key, its first 13 characters so you can tell keys apart, the name you gave it, and when it was created, last used and revoked. We show the key itself once, so we cannot read it back." },
      { lead: "Usage numbers", text: "pages and requests each month, to apply the plan's limit, and one record per call with the time, the key, the endpoint, the format, the size in bytes, the pages, the duration and the status code. Never file names or content. Call records are deleted once they are 90 days old: the API checks for them, at most once an hour, as it handles requests." },
      { lead: "API log lines", text: "each call to the API writes one log line with your account number, the key's first 13 characters, the endpoint, the status code, the pages billed, the duration and a request ID. A day with unusually many pages adds a line with your account number and the day's pages, and a usage record that cannot be saved adds one with the account number, endpoint, status and pages. Never an email, a file name or content." },
      { lead: "Your invite", text: "if you were invited, your email on the invite list, with any note we added, which lets you create keys." },
      { lead: "The access form", text: "the \"Need more?\" form on the dashboard keeps the email you enter, the pages a month you expect and your note, so we can reply." },
    ],
    after: [
      "You can delete your account from the dashboard. It removes the email, name and picture, the GitHub link, your keys, your usage records, your access requests and your invite, and it cannot be undone. A deleted key stops working within 60 seconds, as a revoked one does. API log lines already written stay in Google Cloud Logging until its retention period removes them; they carry the account number, never your email. Documents sent through Papyrus Dev are handled as uploads above: held in memory, converted and discarded.",
    ],
  },
];

export const TERMS_SECTIONS: LegalSection[] = [
  {
    id: "use",
    rail: "Acceptable use",
    icon: "check",
    title: "Use it for lawful work, within the limits.",
    paragraphs: ["When you use Papyrus Cloud, you agree not to:"],
    items: [
      { lead: "Upload unlawful content", text: "or content you have no right to process." },
      { lead: "Get around the limits", text: "such as the size, page and rate limits, with many addresses or scripts built to evade them." },
      { lead: "Fetch private addresses", text: "or try to make the link feature reach addresses that are not on the public internet, including internal networks and cloud metadata services." },
      { lead: "Attack the service", text: "or probe it for weaknesses other than through responsible disclosure through private vulnerability reporting (see /security)." },
    ],
    after: ["We may block traffic that breaks these rules."],
  },
  {
    id: "service",
    rail: "As provided",
    icon: "hosting",
    title: "The service is provided as it is.",
    paragraphs: [
      "Papyrus Cloud is free and comes with no warranty of any kind. A conversion can miss a table, mis-order a column or fail on a damaged file, and the service can be slow or down. Check the output before you rely on it for anything that matters.",
      "To the extent the law allows, Einstein Labs is not liable for loss that comes from using the service. You keep every right you had in your documents and in the Markdown made from them.",
    ],
  },
  {
    id: "limits",
    rail: "Limits",
    icon: "size",
    title: "Limits may change.",
    paragraphs: [
      `Papyrus Cloud's limits today are ${HOSTED_FILE_LABEL} per file and the first ${HOSTED_PDF_PAGES} pages of a PDF, with an approximate per-minute rate limit for each visitor. They exist to keep it free and available. Papyrus Dev's limits come with your plan. We may raise, lower or add limits at any time; the current figures for both are on the pricing page.`,
      "We may also change or end any part of the service, and we may update these terms. The date at the top shows the last change.",
    ],
  },
  {
    id: "license",
    rail: "Open source",
    icon: "license",
    title: "The code is open source.",
    paragraphs: [
      "The Papyrus code, including the engine and this site, is licensed under Apache-2.0, and that license, not these terms, governs your use of the code. PDF support uses PyMuPDF, which is licensed under AGPL-3.0. These terms cover the hosted service only.",
    ],
  },
];

function textOf(sections: LegalSection[]): string {
  return sections
    .flatMap((section) => [
      section.title,
      ...section.paragraphs,
      ...(section.items ?? []).map((item) => `${item.lead} ${item.text}`),
      ...(section.after ?? []),
    ])
    .join("\n");
}

export const PRIVACY_TEXT = textOf(PRIVACY_SECTIONS);
export const TERMS_TEXT = textOf(TERMS_SECTIONS);
