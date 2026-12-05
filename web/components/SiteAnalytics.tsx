"use client";

import { Analytics } from "@vercel/analytics/next";
import { analyticsEvent } from "@/lib/analytics";

/** Vercel Analytics, recording only the site's own page paths (see `analyticsUrl`). */
export function SiteAnalytics() {
  return <Analytics beforeSend={analyticsEvent} />;
}
