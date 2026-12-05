import { redirect } from "next/navigation";
import { currentAccount, signOut } from "@/auth";
import { clearAccountHint } from "@/lib/server/account-hint";

/**
 * Where /dashboard sends a session whose account no longer exists (deleted,
 * perhaps on another device): it clears the cookie and goes to /signin.
 * A live account is never signed out here, so a link to this route can't
 * be used to sign anyone out.
 */
export async function GET() {
  const account = await currentAccount();
  if (account === "gone") {
    await clearAccountHint();
    await signOut({ redirectTo: "/signin" });
  }
  // No session at all: a leftover hint would only mislabel the nav.
  if (!account) await clearAccountHint();
  redirect(account ? "/dashboard" : "/signin");
}
