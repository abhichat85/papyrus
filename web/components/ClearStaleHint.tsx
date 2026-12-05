"use client";

import { useEffect } from "react";
import { clearHintIn } from "@/lib/account-hint";

/**
 * Rendered only where the server has just found no session (/signin): a
 * leftover sign-in hint would keep the nav saying "Dashboard", so remove it.
 * A page render cannot set cookies, hence the client.
 */
export default function ClearStaleHint() {
  useEffect(() => {
    clearHintIn(document, window.location.protocol === "https:");
  }, []);
  return null;
}
