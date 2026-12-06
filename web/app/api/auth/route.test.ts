import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const handlers = { GET: vi.fn(), POST: vi.fn() };
vi.mock("@/auth", () => ({ handlers }));
vi.mock("@/lib/server/auth-setup", () => ({ authConfigured: () => true }));

const { GET, POST } = await import("./[...nextauth]/route");

const req = (path: string, method = "GET") => new NextRequest(`https://site.test/api/auth${path}`, { method });
const answer = (status: number, headers: [string, string][] = []) => {
  const response = new Response(null, { status });
  for (const [k, v] of headers) response.headers.append(k, v);
  return response;
};
const SESSION = ["set-cookie", "authjs.session-token=abc; Path=/; HttpOnly"] as [string, string];

beforeEach(() => {
  handlers.GET.mockReset();
  handlers.POST.mockReset();
});

describe("the auth route's sign-in hint", () => {
  it("adds pd_hint=1 to a successful GitHub callback, keeping Auth.js's cookies and Location", async () => {
    handlers.GET.mockResolvedValue(answer(302, [["location", "https://site.test/dashboard"], SESSION, ["set-cookie", "authjs.csrf-token=x; Path=/"]]));
    const response = await GET(req("/callback/github?code=1"));
    const cookies = response.headers.getSetCookie();
    expect(response.headers.get("location")).toBe("https://site.test/dashboard");
    expect(cookies).toContain(SESSION[1]);
    expect(cookies).toContain("authjs.csrf-token=x; Path=/");
    expect(cookies.some((c) => c.startsWith("pd_hint=1;"))).toBe(true);
  });

  it("adds no hint to an error redirect, or a callback that set no session", async () => {
    handlers.GET.mockResolvedValue(answer(302, [["location", "https://site.test/signin?error=Configuration"], SESSION]));
    expect((await GET(req("/callback/github?code=1"))).headers.getSetCookie().join()).not.toContain("pd_hint");
    handlers.GET.mockResolvedValue(answer(302, [["location", "https://site.test/dashboard"]]));
    expect((await GET(req("/callback/github?code=1"))).headers.getSetCookie().join()).not.toContain("pd_hint");
  });

  it("leaves /session and /csrf responses unchanged", async () => {
    for (const path of ["/session", "/csrf"]) {
      handlers.GET.mockResolvedValue(answer(200, [SESSION]));
      const response = await GET(req(path));
      expect(response.headers.getSetCookie()).toEqual([SESSION[1]]);
    }
  });

  it("appends the clear cookie to POST /signout, and nothing to other POSTs", async () => {
    handlers.POST.mockResolvedValue(answer(302, [["location", "https://site.test/"]]));
    const out = await POST(req("/signout", "POST"));
    expect(out.headers.getSetCookie().some((c) => /^pd_hint=;.*Max-Age=0/.test(c))).toBe(true);
    handlers.POST.mockResolvedValue(answer(302, [["location", "https://site.test/"]]));
    expect((await POST(req("/signin/github", "POST"))).headers.getSetCookie()).toEqual([]);
  });

  it("passes Auth.js's immutable error redirect through when sign-out has no CSRF token, rather than a 500", async () => {
    // Response.redirect() headers are immutable: appending to them used to throw.
    handlers.POST.mockResolvedValue(Response.redirect("https://site.test/signin?error=MissingCSRF", 302));
    const out = await POST(req("/signout", "POST"));
    expect(out.status).toBe(302);
    expect(out.headers.get("location")).toBe("https://site.test/signin?error=MissingCSRF");
    expect(out.headers.getSetCookie().join()).not.toContain("pd_hint");
  });

  it("still clears the hint when a successful sign-out comes back as an immutable redirect", async () => {
    handlers.POST.mockResolvedValue(Response.redirect("https://site.test/", 302));
    const out = await POST(req("/signout", "POST"));
    expect(out.headers.getSetCookie().some((c) => /^pd_hint=;.*Max-Age=0/.test(c))).toBe(true);
  });

  it("answers 400 if Auth.js throws", async () => {
    handlers.POST.mockRejectedValue(new Error("MissingCSRF"));
    expect((await POST(req("/signout", "POST"))).status).toBe(400);
    handlers.GET.mockRejectedValue(new Error("boom"));
    expect((await GET(req("/session"))).status).toBe(400);
  });
});
