"use client";

import { useEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { trackPageview } from "@/lib/analytics";

/**
 * A PostHog page view on load and on each client-side route change, with
 * only the site's own page path (see `analyticsUrl`). No script tag, no
 * autocapture, no recording: just the capture request in lib/analytics.ts.
 */
export function SiteAnalytics() {
  const pathname = usePathname();
  const sent = useRef<string | null>(null);
  useEffect(() => {
    if (sent.current === pathname) return;
    sent.current = pathname;
    trackPageview();
  }, [pathname]);
  return null;
}
