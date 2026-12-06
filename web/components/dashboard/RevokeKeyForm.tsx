"use client";

import { useEffect, useRef, useState } from "react";
import Ico from "@/components/Ico";
import { capturePostHog } from "@/components/SiteAnalytics";

/**
 * Revokes one key, behind a second click: revocation can't be undone, so
 * the first click only asks, and "Yes, revoke" sends the form.
 */
export default function RevokeKeyForm({ action, keyId, name }: { action: (form: FormData) => Promise<void>; keyId: string; name: string }) {
  const [asking, setAsking] = useState(false);
  const confirm = useRef<HTMLButtonElement>(null);
  const ask = useRef<HTMLButtonElement>(null);
  const [returnFocus, setReturnFocus] = useState(false);
  const revokeKey = async (form: FormData) => {
    await action(form);
    capturePostHog("api_key_revoked");
  };

  useEffect(() => {
    if (asking) confirm.current?.focus();
    else if (returnFocus) ask.current?.focus();
  }, [asking, returnFocus]);

  return (
    <form action={revokeKey} className="dash-revoke">
      <input type="hidden" name="keyId" value={keyId} />
      {asking ? (
        <span role="group" aria-label={`Revoke ${name}? This can't be undone.`} className="dash-revoke-ask">
          <span className="dash-revoke-q">Can&apos;t be undone.</span>
          <button ref={confirm} type="submit" className="btn btn--small" aria-label={`Yes, revoke ${name}`}>
            <Ico name="revoke" />
            Yes, revoke
          </button>
          <button
            type="button"
            className="btn btn--ghost btn--small"
            onClick={() => {
              setReturnFocus(true);
              setAsking(false);
            }}
          >
            Cancel
          </button>
        </span>
      ) : (
        <button ref={ask} type="button" className="btn btn--ghost btn--small" aria-label={`Revoke ${name}`} onClick={() => setAsking(true)}>
          <Ico name="revoke" />
          Revoke
        </button>
      )}
    </form>
  );
}
