"use client";

import Link from "next/link";
import { useSyncExternalStore } from "react";
import Ico from "@/components/Ico";
import { accountLabel, hasAccountHint } from "@/lib/account-hint";

const subscribe = () => () => {};

/** True in the browser once hydrated with the hint cookie present; false on the server and during hydration. */
export function useSignedInHint(): boolean {
  return useSyncExternalStore(subscribe, () => hasAccountHint(document.cookie), () => false);
}

/**
 * The nav's account link. It renders "Sign in" (so the page can stay static)
 * and swaps to "Dashboard" after mount when the hint cookie is present.
 * Either way it goes to /dashboard, which decides on the server.
 */
export default function NavAccountLink() {
  const signedIn = useSignedInHint();
  return (
    <Link className="nav-signin" href="/dashboard">
      <Ico name={signedIn ? "dev" : "signIn"} />
      {accountLabel(signedIn)}
    </Link>
  );
}
