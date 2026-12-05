"use client";

import { useActionState } from "react";
import Ico from "@/components/Ico";

type State = { ok?: boolean; error?: string };

/** "Need more?": a request for more pages, and for the uninvited, the access request. */
export default function AccessRequestForm({
  action,
  email,
  submitLabel,
}: {
  action: (state: State, form: FormData) => Promise<State>;
  email: string;
  submitLabel: string;
}) {
  const [state, submit, pending] = useActionState(action, {});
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
      <label className="tool-field">
        <span className="tool-label">Email</span>
        <input className="tool-input" name="email" type="email" defaultValue={email} autoComplete="email" required />
      </label>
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
