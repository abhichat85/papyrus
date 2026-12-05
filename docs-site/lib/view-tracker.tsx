"use client";

import { usePathname } from "next/navigation";
import { useEffect } from "react";
import { pageOf, track } from "./analytics";

/** Sends `docs_viewed` once per page view, with the page slug only. */
export function DocsViewTracker() {
  const pathname = usePathname();
  useEffect(() => {
    if (pathname) track("docs_viewed", { page: pageOf(pathname) });
  }, [pathname]);
  return null;
}
