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
});
