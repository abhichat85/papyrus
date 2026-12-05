/**
 * Every public page, read from the sitemap so a new page is checked the
 * moment it is listed. The link trick (/<url>) and share pages (/s/<token>)
 * are not in the sitemap and are left out on purpose.
 */
import sitemap from "../app/sitemap";

export const PAGES: string[] = sitemap().map((entry) => new URL(entry.url).pathname);
