import "server-only";
import { cookies } from "next/headers";
import { HINT_COOKIE } from "@/lib/account-hint";

/**
 * Clear the sign-in hint (see lib/account-hint.ts) from a server action or
 * route, before the call that signs the visitor out and redirects. Setting
 * it is done where the sign-in completes: app/api/auth/[...nextauth]/route.ts.
 */
export async function clearAccountHint(): Promise<void> {
  (await cookies()).set(HINT_COOKIE, "", {
    path: "/",
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    maxAge: 0,
    expires: new Date(0),
  });
}
