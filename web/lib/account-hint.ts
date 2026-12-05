/**
 * The sign-in hint: a plain cookie, `pd_hint=1`, that lets the static nav show
 * "Dashboard" instead of "Sign in" after the page loads. It carries no
 * identity and grants nothing (the session itself is the httpOnly Auth.js
 * cookie, and every server check stays authoritative). A stale hint costs one
 * wrong label: /dashboard still sends a visitor without a session to /signin.
 * Safe to import from client and server code.
 */
export const HINT_COOKIE = "pd_hint";
/** Auth.js's default JWT session lifetime, 30 days, in seconds. */
export const HINT_MAX_AGE = 30 * 24 * 60 * 60;

/** The Set-Cookie value that sets (signedIn) or clears (not) the hint. */
export function hintSetCookie(signedIn: boolean, secure: boolean): string {
  const base = `${HINT_COOKIE}=${signedIn ? "1" : ""}; Path=/; SameSite=Lax`;
  const tail = secure ? "; Secure" : "";
  return signedIn ? `${base}; Max-Age=${HINT_MAX_AGE}${tail}` : `${base}; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT${tail}`;
}

/** Whether a `document.cookie` / Cookie header string carries the hint. */
export function hasAccountHint(cookie: string): boolean {
  return cookie.split(";").some((part) => part.trim() === `${HINT_COOKIE}=1`);
}

/** The nav's account link label. */
export function accountLabel(signedIn: boolean): "Dashboard" | "Sign in" {
  return signedIn ? "Dashboard" : "Sign in";
}

/** Remove a leftover hint from a document, if it carries one. Returns whether it did. */
export function clearHintIn(doc: { cookie: string }, secure: boolean): boolean {
  if (!hasAccountHint(doc.cookie)) return false;
  doc.cookie = hintSetCookie(false, secure);
  return true;
}
