/**
 * Where the site's links point. Some destinations (the docs site, the
 * benchmark page, the dashboard) don't exist yet; until they do, the
 * links go to the closest real thing rather than to a 404.
 */
export const GITHUB = "https://github.com/abhichat85/papyrus";
export const DOCS_URL = `${GITHUB}#readme`;
export const BENCHMARK_URL = `${GITHUB}/blob/main/bench/RESULTS.md`;
export const LICENSE_URL = `${GITHUB}/blob/main/LICENSE`;
export const ISSUES_URL = `${GITHUB}/issues`;
export const DEV_ACCESS_URL = `${GITHUB}/issues/new?title=${encodeURIComponent("Papyrus Dev beta access")}&labels=dev-access`;
export const TEAMS_URL = `${GITHUB}/issues/new?title=${encodeURIComponent("Papyrus Cloud for teams")}&labels=cloud-teams`;
export const CONVERT_HREF = "/#convert";
