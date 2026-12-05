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
 * The sign-in hint is set where the sign-in completes: the GitHub callback's
 * redirect. A server-set cookie on that response is the one reliable place
 * in next-auth v5 (events and callbacks have no response to write to, and
 * the redirect target is a server component that cannot set cookies). A
 * redirect back to an error page is not a sign-in.
 */
export async function GET(request: NextRequest) {
  if (!authConfigured()) return off();
  const response = await handlers.GET(request);
  const location = response.headers.get("location") ?? "";
  const signedIn =
    request.nextUrl.pathname.endsWith("/callback/github") &&
    response.status >= 300 &&
    response.status < 400 &&
    !/[?&]error=/.test(location) &&
    response.headers.getSetCookie().some((c) => /session-token=[^;]+/.test(c));
  if (signedIn) response.headers.append("set-cookie", hintSetCookie(true, secure()));
  return response;
}

/** Auth.js's own sign-out endpoint clears the session; the hint goes with it. */
export async function POST(request: NextRequest) {
  if (!authConfigured()) return off();
  const response = await handlers.POST(request);
  if (request.nextUrl.pathname.endsWith("/signout")) response.headers.append("set-cookie", hintSetCookie(false, secure()));
  return response;
}
