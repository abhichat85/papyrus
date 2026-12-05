import plans from "../content/plans.json";

/**
 * Papyrus Dev's Free plan, the only plan in 1.0. The figures come from
 * src/papyrus/hosted/plans.py, written to content/plans.json by
 * scripts/sync_web_content.py (tests/test_web_content_sync.py fails when
 * the copy drifts), so /pricing and /dev state what the API enforces.
 */
export const FREE_PLAN = plans.free;

const number = new Intl.NumberFormat("en-US");
const megabytes = `${FREE_PLAN.max_file_bytes / (1024 * 1024)} MB`;

/** The Free plan as rows: a label and its figure. */
export const FREE_LIMITS: [string, string][] = [
  ["Pages a month", number.format(FREE_PLAN.pages_per_month)],
  ["File size", megabytes],
  ["Pages per document", String(FREE_PLAN.max_pages_per_document)],
  ["Requests", `${FREE_PLAN.requests_per_minute} a minute`],
  ["Active keys", `up to ${FREE_PLAN.max_keys}`],
];

/** The pricing card's points for Papyrus Dev. */
export const DEV_PLAN_POINTS: string[] = [
  `${number.format(FREE_PLAN.pages_per_month)} pages a month`,
  `${megabytes}, ${FREE_PLAN.max_pages_per_document} pages per document`,
  `${FREE_PLAN.requests_per_minute} requests a minute, up to ${FREE_PLAN.max_keys} keys`,
  "Paid plans coming: ask for more pages from the dashboard",
];

/** "10 MB" and "50 per document": the short forms the comparison table uses. */
export const FREE_FILE_LABEL = megabytes;
export const FREE_DOC_PAGES = FREE_PLAN.max_pages_per_document;
