"use client";

import { useActionState } from "react";
import CopyButton from "@/components/CopyButton";
import Ico from "@/components/Ico";
import { capturePostHog } from "@/components/SiteAnalytics";

type State = { key?: string; error?: string };

/**
 * Names and creates a key, then shows it once with a Copy button. The key
 * lives only in this component's state: a reload shows its prefix alone.
 */
export default function CreateKeyForm({ action }: { action: (state: State, form: FormData) => Promise<State> }) {
  const createKey = async (previous: State, form: FormData) => {
    const next = await action(previous, form);
    if (next.key) capturePostHog("api_key_created", { plan: "free" });
    return next;
  };
  const [state, submit, pending] = useActionState(createKey, {});
  return (
    <div className="dash-create">
      <form action={submit} className="dash-form-row">
        <label className="tool-field">
          <span className="tool-label">Key name</span>
          <input className="tool-input" name="name" type="text" placeholder="laptop" autoComplete="off" required />
        </label>
        <button type="submit" className="btn" disabled={pending}>
          <Ico name="add" />
          {pending ? "Creating…" : "Create key"}
        </button>
      </form>

      {state.error ? (
        <p className="tool-notice tool-notice--error" role="alert">
          {state.error}
        </p>
      ) : null}

      {state.key ? (
        <div className="dash-newkey" role="status">
          <p className="warn-head">
            <Ico name="doneWarn" />
            <strong>You won&apos;t see this key again.</strong> Copy it now and keep it somewhere safe.
          </p>
          <div className="dash-keywell">
            <code data-testid="new-key">{state.key}</code>
            <CopyButton text={state.key} label="Copy key" icon className="btn btn--ghost" />
          </div>
        </div>
      ) : null}
    </div>
  );
}
