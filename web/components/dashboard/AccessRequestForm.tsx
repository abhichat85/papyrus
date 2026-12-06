"use client";

import { useActionState } from "react";
import Ico from "@/components/Ico";
import { capturePostHog } from "@/components/SiteAnalytics";

type State = { ok?: boolean; error?: string };

/**
 * "Need more?": a request for more pages, and for the uninvited, the access
 * request. The email typed here is only where we reply; invites are matched
 * to the session's verified GitHub email, shown read-only beside it.
 */
export default function AccessRequestForm({
  action,
  email,
  submitLabel,
}: {
  action: (state: State, form: FormData) => Promise<State>;
  /** The verified primary email from GitHub, or null when it has none. */
  email: string | null;
  submitLabel: string;
}) {
  const requestAccess = async (previous: State, form: FormData) => {
    const next = await action(previous, form);
    if (next.ok) capturePostHog("access_request_submitted", { request_type: submitLabel === "Ask for more pages" ? "allowance" : "access" });
    return next;
  };
  const [state, submit, pending] = useActionState(requestAccess, {});
  if (state.ok) {
    return (
      <p className="tool-notice" role="status">
        <span className="with-ico">
          <Ico name="done" />
          Thanks, we have your request. We&apos;ll reply by email.
        </span>
      </p>
    );
  }
  return (
    <form action={submit} className="dash-form">
      <div className="tool-field">
        <label className="tool-field">
          <span className="tool-label">Reply-to email</span>
          <input
            className="tool-input"
            name="email"
            type="email"
            defaultValue={email ?? ""}
            autoComplete="email"
            aria-describedby="invite-match"
            required
          />
        </label>
        <p id="invite-match" className="ledger-note" data-testid="invite-match">
          {email ? (
            <>
              Invites are matched to <strong>{email}</strong>, your verified GitHub email.
            </>
          ) : (
            <>Your GitHub account has no verified primary email, so an invite can&apos;t be matched to it yet.</>
          )}
        </p>
      </div>
      <label className="tool-field">
        <span className="tool-label">Expected pages a month</span>
        <input className="tool-input" name="monthlyPages" type="text" inputMode="numeric" placeholder="5,000" autoComplete="off" />
      </label>
      <label className="tool-field dash-form-wide">
        <span className="tool-label">What you&apos;re building (optional)</span>
        <textarea className="tool-textarea" name="note" maxLength={2000} rows={3} />
      </label>
      {state.error ? (
        <p className="tool-notice tool-notice--error dash-form-wide" role="alert">
          {state.error}
        </p>
      ) : null}
      <div className="dash-form-wide">
        <button type="submit" className="btn" disabled={pending}>
          <Ico name="next" />
          {pending ? "Sending…" : submitLabel}
        </button>
      </div>
    </form>
  );
}
