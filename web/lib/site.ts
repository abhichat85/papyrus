/**
 * Where the site's links point. Some destinations (the docs site, the
 * dashboard) don't exist yet; until they do, the
 * links go to the closest real thing rather than to a 404.
 */
/** The site's own origin, for absolute URLs (canonicals, sitemap, llms.txt). Set SITE_URL once a custom domain is live. */
export const SITE_URL = (process.env.SITE_URL ?? "https://papyrus-web.vercel.app").replace(/\/$/, "");

export const GITHUB = "https://github.com/abhichat85/papyrus";
/** The docs site once it is deployed (NEXT_PUBLIC_DOCS_URL); the README until then. */
export const DOCS_URL = process.env.NEXT_PUBLIC_DOCS_URL ?? `${GITHUB}#readme`;
export const BENCHMARK_URL = "/benchmark";
export const LICENSE_URL = `${GITHUB}/blob/main/LICENSE`;
export const ISSUES_URL = `${GITHUB}/issues`;
export const DEV_ACCESS_URL = `${GITHUB}/issues/new?title=${encodeURIComponent("Papyrus Dev beta access")}&labels=dev-access`;
export const TEAMS_URL = `${GITHUB}/issues/new?title=${encodeURIComponent("Papyrus Cloud for teams")}&labels=cloud-teams`;
export const CONVERT_HREF = "/convert";
