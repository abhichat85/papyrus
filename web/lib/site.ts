/**
 * Where the site's links point. Some destinations (the docs site, the
 * dashboard) don't exist yet; until they do, the
 * links go to the closest real thing rather than to a 404.
 */
/** The site's own origin, for absolute URLs (canonicals, sitemap, llms.txt). Set SITE_URL once a custom domain is live. */
export const SITE_URL = (process.env.SITE_URL ?? "https://papyrus-web.vercel.app").replace(/\/$/, "");

export const GITHUB = "https://github.com/abhichat85/papyrus";
/** NEXT_PUBLIC_DOCS_URL trimmed and without a trailing slash; undefined when unset or empty. */
export function docsSiteUrl(value: string | undefined): string | undefined {
  return value?.trim().replace(/\/+$/, "") || undefined;
}

/** The docs link: the docs site once it is deployed, the README until then. */
export function docsUrl(value: string | undefined): string {
  return docsSiteUrl(value) || `${GITHUB}#readme`;
}

export const DOCS_SITE_URL = docsSiteUrl(process.env.NEXT_PUBLIC_DOCS_URL);
export const DOCS_URL = docsUrl(process.env.NEXT_PUBLIC_DOCS_URL);
export const BENCHMARK_URL = "/benchmark";
export const LICENSE_URL = `${GITHUB}/blob/main/LICENSE`;
export const ISSUES_URL = `${GITHUB}/issues`;
/** Papyrus Dev access: sign in with GitHub, then ask from the dashboard (/dashboard sends a visitor to /signin). */
export const DEV_ACCESS_URL = "/dashboard";
export const TEAMS_URL = `${GITHUB}/issues/new?title=${encodeURIComponent("Papyrus Cloud for teams")}&labels=cloud-teams`;
export const CONVERT_HREF = "/convert";
