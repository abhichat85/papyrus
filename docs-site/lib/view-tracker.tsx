"use client";

import { useEffect } from "react";
import { track } from "./analytics";

/**
 * Sends `docs_viewed` once per page view. Rendered only by the docs page
 * for a page that exists, with that page's slug (`viewedPage`), so 404s
 * and arbitrary paths are never sent.
 */
export function DocsViewTracker({ page }: { page: string }) {
  useEffect(() => {
    track("docs_viewed", { page });
  }, [page]);
  return null;
}
