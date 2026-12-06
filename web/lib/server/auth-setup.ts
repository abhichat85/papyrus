import type { Adapter } from "next-auth/adapters";

/**
 * The parts of sign-in that can be tested without running Auth.js: whether
 * this server is configured for it, how a GitHub profile's email is chosen,
 * and what of a GitHub link is stored. Server code only (auth.ts and the
 * pages that guard on it).
 */

type Env = Record<string, string | undefined>;

const set = (value: string | undefined) => Boolean(value?.trim());

/** Sessions can be read: there is a secret to sign them and a database for users. */
export function authConfigured(env: Env = process.env): boolean {
  return set(env.AUTH_SECRET) && set(env.DATABASE_URL);
}

/** A visitor can sign in: sessions work and the GitHub OAuth app is set. */
export function signInConfigured(env: Env = process.env): boolean {
  return authConfigured(env) && set(env.AUTH_GITHUB_ID) && set(env.AUTH_GITHUB_SECRET);
}

/**
 * The account's primary address, lower-cased, only when GitHub has verified
 * it; null otherwise. Never another address: invites are matched on this,
 * so an unverified or secondary address must not stand in for it.
 */
export function verifiedPrimaryEmail(emails: unknown): string | null {
  if (!Array.isArray(emails)) return null;
  const primary = emails.find((entry) => entry?.primary === true && entry?.verified === true);
  return typeof primary?.email === "string" ? primary.email.toLowerCase() : null;
}

const API = "https://api.github.com";

/**
 * The GitHub user, with `email` replaced by the verified primary address
 * from /user/emails (needs the `user:email` scope) or null. Auth.js's own
 * GitHub provider keeps the public profile email, which may be a secondary
 * address, and falls back to an unverified one.
 */
export async function githubProfile(
  accessToken: string,
  fetcher: (url: string, init: RequestInit) => Promise<Response> = fetch,
): Promise<Record<string, unknown> & { email: string | null }> {
  const init: RequestInit = {
    headers: {
      Authorization: `Bearer ${accessToken}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "papyrus-web",
    },
  };
  const user = await fetcher(`${API}/user`, init);
  if (!user.ok) throw new Error(`GitHub did not return the user (HTTP ${user.status}).`);
  const profile = (await user.json()) as Record<string, unknown>;
  const emails = await fetcher(`${API}/user/emails`, init);
  if (!emails.ok) {
    // Status only, never an address. A 403/404 here usually means a GitHub App
    // without the "Email addresses" permission (deploy/DEV-BETA.md, step 4).
    console.warn(`GitHub /user/emails answered HTTP ${emails.status}; the account gets no verified email.`);
  }
  return { ...profile, email: emails.ok ? verifiedPrimaryEmail(await emails.json()) : null };
}

/**
 * The adapter, storing a GitHub link without its OAuth tokens. Papyrus never
 * calls GitHub after sign-in, so it keeps the provider and account id only.
 */
export function withoutTokens(adapter: Adapter): Adapter {
  const link = adapter.linkAccount;
  if (!link) return adapter;
  return {
    ...adapter,
    linkAccount: (account) =>
      link({ ...account, access_token: undefined, refresh_token: undefined, id_token: undefined, expires_at: undefined }),
  };
}

/** The JWT fields Papyrus reads; Auth.js adds name and picture, and `sub` is the account id. */
type Token = { sub?: string; email?: string | null; [field: string]: unknown };

/**
 * Auth.js's `jwt` callback. On each sign-in the email is taken fresh from
 * the GitHub profile (githubProfile's verified primary address, or null):
 * the stored user's address can be stale, and invites are matched on it.
 * The OAuth account Auth.js also passes in is never read, so no GitHub
 * token reaches the cookie.
 */
export function jwtCallback<T extends Token>({
  token,
  profile,
  trigger,
}: {
  token: T;
  profile?: { email?: unknown; [field: string]: unknown };
  trigger?: "signIn" | "signUp" | "update";
  [rest: string]: unknown;
}): T {
  if ((trigger === "signIn" || trigger === "signUp") && profile) {
    return { ...token, email: typeof profile.email === "string" ? profile.email : null };
  }
  return token;
}

/**
 * Auth.js's `session` callback: the session as Auth.js built it, plus the
 * account id (`token.sub`) and the verified email from the token, or null.
 * Nothing else from the token is copied.
 */
export function sessionCallback<S extends { user?: object; expires: string }>({
  session,
  token,
}: {
  session: S;
  token: Token;
  [rest: string]: unknown;
}): S & { user: { id: string; email: string | null } } {
  const email = typeof token.email === "string" ? token.email : null;
  return { ...session, user: { ...session.user, id: token.sub ?? "", email } };
}
