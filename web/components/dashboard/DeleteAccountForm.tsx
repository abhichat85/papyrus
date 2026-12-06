"use client";

import { useActionState, useState } from "react";
import Ico from "@/components/Ico";
import { capturePostHog, resetPostHogIdentity } from "@/components/SiteAnalytics";

type State = { error?: string };

const PHRASE = "delete my account";

/** Account deletion, behind a typed confirmation (the server checks it too). */
export default function DeleteAccountForm({ action }: { action: (state: State, form: FormData) => Promise<State> }) {
  const deleteAccount = async (previous: State, form: FormData) => {
    if (form.get("confirm")?.toString().trim().toLowerCase() === PHRASE) {
      capturePostHog("account_deletion_requested");
      resetPostHogIdentity();
    }
    return action(previous, form);
  };
  const [state, submit, pending] = useActionState(deleteAccount, {});
  const [typed, setTyped] = useState("");
  const ready = typed.trim().toLowerCase() === PHRASE;
  return (
    <form action={submit} className="dash-form-row">
      <label className="tool-field">
        <span className="tool-label">
          Type <strong>{PHRASE}</strong> to confirm
        </span>
        <input
          className="tool-input"
          name="confirm"
          type="text"
          autoComplete="off"
          spellCheck={false}
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
        />
      </label>
      <button type="submit" className="btn btn--ghost" disabled={!ready || pending}>
        <Ico name="remove" />
        {pending ? "Deleting…" : "Delete account"}
      </button>
      {state.error ? (
        <p className="tool-notice tool-notice--error" role="alert">
          {state.error}
        </p>
      ) : null}
    </form>
  );
}
