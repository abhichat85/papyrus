import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { HINT_MAX_AGE, accountLabel, clearHintIn, hasAccountHint, hintSetCookie } from "./account-hint";

describe("the sign-in hint", () => {
  it("is recognised only as pd_hint=1 among other cookies", () => {
    expect(hasAccountHint("")).toBe(false);
    expect(hasAccountHint("a=b; pd_hint=1; c=d")).toBe(true);
    expect(hasAccountHint("pd_hint=1")).toBe(true);
    expect(hasAccountHint("pd_hint=0")).toBe(false);
    expect(hasAccountHint("xpd_hint=1")).toBe(false);
  });

  it("is set site-wide, readable by script, for the session's lifetime", () => {
    const cookie = hintSetCookie(true, true);
    expect(cookie).toContain("pd_hint=1");
    expect(cookie).toContain("Path=/");
    expect(cookie).toContain("SameSite=Lax");
    expect(cookie).toContain(`Max-Age=${HINT_MAX_AGE}`);
    expect(cookie).toContain("Secure");
    expect(cookie).not.toContain("HttpOnly");
    expect(hintSetCookie(true, false)).not.toContain("Secure");
  });

  it("is cleared with the same path, immediately", () => {
    const cookie = hintSetCookie(false, true);
    expect(cookie).toMatch(/^pd_hint=;/);
    expect(cookie).toContain("Path=/");
    expect(cookie).toContain("Max-Age=0");
  });

  it("labels the link", () => {
    expect(accountLabel(false)).toBe("Sign in");
    expect(accountLabel(true)).toBe("Dashboard");
  });
});

describe("the hint is cleared wherever a session ends", () => {
  const read = (file: string) => readFileSync(new URL(`../${file}`, import.meta.url), "utf8");
  it("clears it in sign-out, account deletion, the stale-session path and Auth.js's signout endpoint", () => {
    const actions = read("app/dashboard/actions.ts");
    expect(actions.match(/await clearAccountHint\(\);\s*\n\s*await signOut/g)?.length).toBe(3);
    expect(read("app/dashboard/signed-out/route.ts")).toContain("clearAccountHint()");
    const route = read("app/api/auth/[...nextauth]/route.ts");
    expect(route).toContain("hintSetCookie(false");
    expect(route).toContain("hintSetCookie(true");
  });
});

describe("clearing a stale hint on /signin", () => {
  it("writes the clear cookie when the hint is present, and does nothing otherwise", () => {
    const stale = { cookie: "a=b; pd_hint=1" };
    expect(clearHintIn(stale, true)).toBe(true);
    expect(stale.cookie).toMatch(/^pd_hint=;.*Max-Age=0.*Secure/);
    const none = { cookie: "a=b" };
    expect(clearHintIn(none, false)).toBe(false);
    expect(none.cookie).toBe("a=b");
  });
});
