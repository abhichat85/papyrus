/**
 * The hosted site's limits, in one place. The engine behind the site runs
 * with PAPYRUS_MAX_FILE_BYTES=4194304 and PAPYRUS_MAX_PDF_PAGES=40
 * (deploy/cloudrun.sh); /terms#limits and docs/cloud.md state the same
 * figures, and limits.test.ts pins all three to these constants. Papyrus
 * Core on your own machine defaults to 50 MB and 2,000 pages.
 */

/** The largest file the hosted converter takes. */
export const HOSTED_FILE_BYTES = 4 * 1024 * 1024;
export const HOSTED_FILE_LABEL = "4 MB";
/** The hosted converter reads the first this-many pages of a PDF. */
export const HOSTED_PDF_PAGES = 40;

/** What the hosted engine runs with beyond file size and pages (deploy/cloudrun.sh). */
export const HOSTED_SECONDS = 40;
export const HOSTED_ARCHIVE_MEMBERS = 100;
/** What one archive may inflate to, nested archives included. */
export const HOSTED_ARCHIVE_BYTES = 32 * 1024 * 1024;
export const HOSTED_ARCHIVE_LABEL = "32 MB";
export const HOSTED_RATE_PER_MINUTE = 20;

/** Papyrus Core's own defaults on your machine (src/papyrus/config.py); you can raise them. */
export const CORE_FILE_LABEL = "50 MB";
export const CORE_PDF_PAGES_LABEL = "2,000";

/** "4 MB, first 40 pages": the short form for a plan card. */
export const HOSTED_LIMITS_SHORT = `${HOSTED_FILE_LABEL}, first ${HOSTED_PDF_PAGES} pages`;

/** A public link's fetch: the whole fetch must finish in this time, through at most this many redirects. */
export const LINK_TIMEOUT_SECONDS = 15;
export const LINK_MAX_REDIRECTS = 3;
