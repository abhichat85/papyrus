"use client";

import { useCallback, useMemo } from "react";
import { Analytics, type BeforeSendEvent } from "@vercel/analytics/next";
import { analyticsEvent } from "./analytics";

/** Vercel Analytics, restricted to the docs' own pages (see `analyticsEvent`). */
export function DocsAnalytics({ pages }: { pages: string[] }) {
  const known = useMemo(() => new Set(pages), [pages]);
  const beforeSend = useCallback((event: BeforeSendEvent) => analyticsEvent(event, known), [known]);
  return <Analytics beforeSend={beforeSend} />;
}
