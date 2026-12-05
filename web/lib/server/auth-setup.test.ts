import type { AdapterAccount } from "next-auth/adapters";
import { describe, expect, it, vi } from "vitest";
import {
  authConfigured,
  githubProfile,
  jwtCallback,
  sessionCallback,
  signInConfigured,
  verifiedPrimaryEmail,
  withoutTokens,
} from "./auth-setup";

describe("authConfigured", () => {
  it("needs both AUTH_SECRET and DATABASE_URL", () => {
    expect(authConfigured({})).toBe(false);
    expect(authConfigured({ AUTH_SECRET: "s" })).toBe(false);
    expect(authConfigured({ DATABASE_URL: "postgresql://x" })).toBe(false);
    expect(authConfigured({ AUTH_SECRET: " ", DATABASE_URL: "postgresql://x" })).toBe(false);
    expect(authConfigured({ AUTH_SECRET: "s", DATABASE_URL: "postgresql://x" })).toBe(true);
  });
});

describe("signInConfigured", () => {
  const base = { AUTH_SECRET: "s", DATABASE_URL: "postgresql://x" };
  it("also needs the GitHub OAuth app", () => {
    expect(signInConfigured(base)).toBe(false);
    expect(signInConfigured({ ...base, AUTH_GITHUB_ID: "id" })).toBe(false);
    expect(signInConfigured({ ...base, AUTH_GITHUB_ID: "id", AUTH_GITHUB_SECRET: "gs" })).toBe(true);
    expect(signInConfigured({ AUTH_GITHUB_ID: "id", AUTH_GITHUB_SECRET: "gs" })).toBe(false);
  });
});

describe("verifiedPrimaryEmail", () => {
  it("takes the primary address only when GitHub has verified it", () => {
    expect(
      verifiedPrimaryEmail([
        { email: "old@example.com", primary: false, verified: true },
        { email: "Dev@Example.com", primary: true, verified: true },
      ]),
    ).toBe("dev@example.com");
    expect(verifiedPrimaryEmail([{ email: "dev@example.com", primary: true, verified: false }])).toBe(null);
  });

  it("never falls back to another address", () => {
    expect(verifiedPrimaryEmail([{ email: "other@example.com", primary: false, verified: true }])).toBe(null);
  });

  it("is null for anything that isn't a list of addresses", () => {
    expect(verifiedPrimaryEmail(undefined)).toBe(null);
    expect(verifiedPrimaryEmail({ message: "Requires authentication" })).toBe(null);
    expect(verifiedPrimaryEmail([{ email: 3, primary: true, verified: true }])).toBe(null);
  });
});

describe("githubProfile", () => {
  const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

  it("replaces the public email with the verified primary one", async () => {
    const fetcher = vi.fn(async (url: string) =>
      url.endsWith("/user/emails")
        ? reply([{ email: "primary@example.com", primary: true, verified: true }])
        : reply({ id: 42, login: "dev", email: "public@example.com" }),
    );
    const profile = await githubProfile("token", fetcher);
    expect(profile).toMatchObject({ id: 42, login: "dev", email: "primary@example.com" });
    const withToken = expect.objectContaining({ headers: expect.objectContaining({ Authorization: "Bearer token" }) });
    expect(fetcher).toHaveBeenCalledWith("https://api.github.com/user", withToken);
    expect(fetcher).toHaveBeenCalledWith("https://api.github.com/user/emails", withToken);
  });

  it("leaves the email empty when GitHub won't list the addresses", async () => {
    const fetcher = vi.fn(async (url: string) =>
      url.endsWith("/user/emails") ? reply({ message: "Not Found" }, 404) : reply({ id: 42, login: "dev", email: "public@example.com" }),
    );
    expect((await githubProfile("token", fetcher)).email).toBe(null);
  });

  it("fails the sign-in when GitHub won't return the user", async () => {
    const fetcher = vi.fn(async () => reply({ message: "Bad credentials" }, 401));
    await expect(githubProfile("token", fetcher)).rejects.toThrow(/GitHub/);
  });
});

describe("withoutTokens", () => {
  it("links the GitHub account without storing its OAuth tokens", async () => {
    const linkAccount = vi.fn(async (account: AdapterAccount) => account);
    const getUser = vi.fn();
    const adapter = withoutTokens({ linkAccount, getUser });
    await adapter.linkAccount!({
      userId: "u1",
      provider: "github",
      type: "oauth",
      providerAccountId: "42",
      access_token: "gho_secret",
      refresh_token: "ghr_secret",
      id_token: "id",
      expires_at: 1,
      scope: "read:user,user:email",
      token_type: "bearer",
    });
    const stored = linkAccount.mock.calls[0][0];
    expect(stored).toMatchObject({ userId: "u1", provider: "github", providerAccountId: "42", scope: "read:user,user:email" });
    expect(stored.access_token).toBeUndefined();
    expect(stored.refresh_token).toBeUndefined();
    expect(stored.id_token).toBeUndefined();
    expect(JSON.stringify(stored)).not.toContain("secret");
    expect(adapter.getUser).toBe(getUser);
  });
});

describe("jwtCallback", () => {
  // What Auth.js hands the callback on a GitHub sign-in: its default token
  // (from the stored user), the OAuth account with its tokens, and the
  // profile githubProfile returned.
  const signIn = {
    token: { sub: "7", name: "Dev", email: "stale@example.com", picture: "https://avatars.example/7" },
    account: {
      provider: "github",
      type: "oauth" as const,
      providerAccountId: "42",
      access_token: "gho_secret",
      refresh_token: "ghr_secret",
      token_type: "bearer" as const,
    },
    profile: { id: 42, login: "dev", email: "primary@example.com" },
    trigger: "signIn" as const,
  };

  it("takes the email fresh from GitHub's verified primary address on sign-in", () => {
    expect(jwtCallback(signIn)).toMatchObject({ sub: "7", email: "primary@example.com" });
    expect(jwtCallback({ ...signIn, trigger: "signUp" }).email).toBe("primary@example.com");
  });

  it("clears the email when GitHub has no verified primary address", () => {
    expect(jwtCallback({ ...signIn, profile: { id: 42, login: "dev", email: null } }).email).toBe(null);
  });

  it("keeps the token's email between sign-ins", () => {
    const token = { sub: "7", email: "primary@example.com" };
    expect(jwtCallback({ token, trigger: "update" })).toEqual(token);
    expect(jwtCallback({ token })).toEqual(token);
  });

  it("never puts an OAuth token in the JWT", () => {
    const token = jwtCallback(signIn);
    expect(JSON.stringify(token)).not.toMatch(/gho_|ghr_|secret/);
    expect(Object.keys(token).sort()).toEqual(["email", "name", "picture", "sub"]);
  });
});

describe("sessionCallback", () => {
  const session = {
    user: { name: "Dev", email: "stale@example.com", image: "https://avatars.example/7" },
    expires: "2027-01-01T00:00:00.000Z",
  };

  it("exposes the account id and the verified email", () => {
    const out = sessionCallback({ session, token: { sub: "7", email: "primary@example.com" } });
    expect(out.user).toMatchObject({ id: "7", email: "primary@example.com", name: "Dev" });
    expect(out.expires).toBe(session.expires);
  });

  it("shows no email rather than an unverified one", () => {
    expect(sessionCallback({ session, token: { sub: "7", email: null } }).user.email).toBe(null);
    expect(sessionCallback({ session, token: { sub: "7" } }).user.email).toBe(null);
  });

  it("carries nothing else from the token", () => {
    const token = { sub: "7", email: "primary@example.com", access_token: "gho_secret", jti: "j" };
    const out = sessionCallback({ session, token });
    expect(JSON.stringify(out)).not.toMatch(/gho_|secret|jti/);
  });
});
