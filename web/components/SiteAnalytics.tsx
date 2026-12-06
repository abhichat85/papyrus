"use client";

import { type ReactNode, useEffect } from "react";
import { Analytics } from "@vercel/analytics/next";
import posthog from "posthog-js";
import { analyticsEvent } from "@/lib/analytics";

const IDENTIFIED_ACCOUNT_KEY = "papyrus-posthog-account-id";
const posthogConfigured = Boolean(process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN?.trim());

type IdentifiedAccount = {
  id: string;
  email: string | null;
  name: string | null;
};

/** Vercel Analytics, recording only the site's own page paths (see `analyticsUrl`). */
export function SiteAnalytics() {
  return <Analytics beforeSend={analyticsEvent} />;
}

/** Sends a browser event only when the initialized client has public configuration. */
export function capturePostHog(event: string, properties?: object) {
  if (posthogConfigured) posthog.capture(event, properties);
}

/** Restores the anonymous analytics state after the authenticated browser session ends. */
export function resetPostHogIdentity() {
  window.localStorage.removeItem(IDENTIFIED_ACCOUNT_KEY);
  if (posthogConfigured) posthog.reset();
}

/**
 * Identifies the authenticated Auth.js account after the dashboard loads.
 * The account id is Auth.js's stable database primary key; email and name are
 * person properties rather than event properties.
 */
export function PostHogIdentity({ account }: { account: IdentifiedAccount }) {
  useEffect(() => {
    if (!posthogConfigured) return;

    const previousAccountId = window.localStorage.getItem(IDENTIFIED_ACCOUNT_KEY);
    if (previousAccountId && previousAccountId !== account.id) posthog.reset();

    const properties: Record<string, string> = {};
    if (account.email) properties.email = account.email;
    if (account.name) properties.name = account.name;

    posthog.identify(account.id, properties);
    window.localStorage.setItem(IDENTIFIED_ACCOUNT_KEY, account.id);
  }, [account.id, account.email, account.name]);

  return null;
}

/** Resets browser identity before delegating sign-out to the dashboard server action. */
export function PostHogSignOutForm({ action, children }: { action: () => Promise<void>; children: ReactNode }) {
  const signOut = async () => {
    capturePostHog("user_signed_out");
    resetPostHogIdentity();
    await action();
  };

  return (
    <form action={signOut}>
      <button type="submit" className="btn btn--ghost btn--small">
        {children}
      </button>
    </form>
  );
}
