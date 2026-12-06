"use client";

import { useEffect, useMemo, useRef } from "react";
import { usePathname } from "next/navigation";
import { trackPageview } from "./analytics";

/** A PostHog page view on load and on each route change, for the docs' own pages only (see `pageAddress`). */
export function DocsAnalytics({ pages }: { pages: string[] }) {
  const known = useMemo(() => new Set(pages), [pages]);
  const pathname = usePathname();
  const sent = useRef<string | null>(null);
  useEffect(() => {
    if (sent.current === pathname) return;
    sent.current = pathname;
    trackPageview(known);
  }, [pathname, known]);
  return null;
}
