import "server-only";
import NeonAdapter from "@auth/neon-adapter";
import NextAuth, { type DefaultSession } from "next-auth";
import GitHub from "next-auth/providers/github";
import { authConfigured, githubProfile, jwtCallback, sessionCallback, withoutTokens } from "@/lib/server/auth-setup";
import { sql } from "@/lib/server/db";
import { accountExists } from "@/lib/server/dev";

declare module "next-auth" {
  interface Session {
    user: DefaultSession["user"] & {
      /** The Papyrus Dev account id (Auth.js's `users.id`). */
      id: string;
      /** The GitHub account's verified primary email, lower-cased; null when it has none. */
      email: string | null;
    };
  }
}

/**
 * Papyrus Dev sign-in: GitHub only, sessions in a signed JWT cookie, users
 * and their GitHub links kept in Neon through Auth.js's adapter. Reads
 * AUTH_SECRET, AUTH_GITHUB_ID, AUTH_GITHUB_SECRET and DATABASE_URL.
 *
 * Where AUTH_SECRET or DATABASE_URL is missing (local dev, CI), nothing
 * here should be called: pages check `authConfigured()` and use
 * `currentSession()`, and the auth route answers 404.
 */
export const { handlers, auth, signIn, signOut } = NextAuth({
  adapter: withoutTokens(NeonAdapter(sql)),
  session: { strategy: "jwt" },
  providers: [
    GitHub({
      // The default scope is "read:user user:email"; user:email lets us read
      // the verified primary address, which invites are matched on.
      authorization: { params: { scope: "read:user user:email" } },
      userinfo: {
        url: "https://api.github.com/user",
        request: ({ tokens }: { tokens: { access_token?: string } }) => githubProfile(tokens.access_token ?? ""),
      },
    }),
  ],
  pages: { signIn: "/signin", error: "/signin" },
  callbacks: { jwt: jwtCallback, session: sessionCallback },
});

/** The signed-in visitor's session, or null when there is none or sign-in isn't configured. */
export async function currentSession() {
  if (!authConfigured()) return null;
  const session = await auth();
  return session?.user?.id ? session : null;
}

export type Account = { id: number; email: string | null; name: string | null };

/**
 * The signed-in Papyrus Dev account: null with no session (or sign-in not
 * configured); "gone" when the session is valid but its account is not,
 * because it was deleted (perhaps on another device) or the token's id is
 * malformed. A "gone" session should be signed out.
 */
export async function currentAccount(): Promise<Account | "gone" | null> {
  const session = await currentSession();
  if (!session) return null;
  const id = Number(session.user.id);
  if (!Number.isSafeInteger(id) || id <= 0 || !(await accountExists(id))) return "gone";
  return { id, email: session.user.email ?? null, name: session.user.name ?? null };
}
