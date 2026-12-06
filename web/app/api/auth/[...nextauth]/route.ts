import type { NextRequest } from "next/server";
import { handlers } from "@/auth";
import { hintSetCookie } from "@/lib/account-hint";
import { authConfigured } from "@/lib/server/auth-setup";

// Auth.js's sign-in, callback, session and sign-out endpoints. Where sign-in
// isn't configured they answer 404, rather than Auth.js's configuration error.
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const off = () => Response.json({ error: "Sign-in isn't configured here.", code: "not_found" }, { status: 404 });

const secure = () => process.env.NODE_ENV === "production";

/**
 * The response with one more cookie. Auth.js answers its error redirects
 * with Response.redirect(), whose headers are immutable, so appending to
 * them throws (a sign-out POST without a CSRF token was a 500). The copy
 * has mutable headers and keeps every other header and cookie.
 */
function withCookie(response: Response, cookie: string): Response {
  const headers = new Headers(response.headers);
  headers.append("set-cookie", cookie);
  return new Response(response.body, { status: response.status, statusText: response.statusText, headers });
}

const isErrorRedirect = (response: Response) => /[?&]error=/.test(response.headers.get("location") ?? "");

/** A request Auth.js itself could not handle: a clean 400, never a 500. */
const badRequest = () =>
  Response.json({ error: "That sign-in request could not be completed.", code: "bad_request" }, { status: 400 });

/**
 * The sign-in hint is set where the sign-in completes: the GitHub callback's
 * redirect. A server-set cookie on that response is the one reliable place
 * in next-auth v5 (events and callbacks have no response to write to, and
 * the redirect target is a server component that cannot set cookies). A
 * redirect back to an error page is not a sign-in.
 */
export async function GET(request: NextRequest) {
  if (!authConfigured()) return off();
  let response: Response;
  try {
    response = await handlers.GET(request);
  } catch {
    return badRequest();
  }
  const signedIn =
    request.nextUrl.pathname.endsWith("/callback/github") &&
    response.status >= 300 &&
    response.status < 400 &&
    !isErrorRedirect(response) &&
    response.headers.getSetCookie().some((c) => /session-token=[^;]+/.test(c));
  return signedIn ? withCookie(response, hintSetCookie(true, secure())) : response;
}

/**
 * Auth.js's own sign-out endpoint clears the session; the hint goes with it.
 * A refused sign-out (no CSRF token: Auth.js redirects to /signin?error=…)
 * signed nobody out, so it keeps the hint and passes the redirect through.
 */
export async function POST(request: NextRequest) {
  if (!authConfigured()) return off();
  let response: Response;
  try {
    response = await handlers.POST(request);
  } catch {
    return badRequest();
  }
  const signedOut = request.nextUrl.pathname.endsWith("/signout") && !isErrorRedirect(response);
  return signedOut ? withCookie(response, hintSetCookie(false, secure())) : response;
}
