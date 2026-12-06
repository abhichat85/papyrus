import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { buildPayload } from "@/lib/share";
import { decodeToken, shareSecret } from "@/lib/server/share-token";
import { POST } from "./route";

const post = (body: string) =>
  POST(new NextRequest("https://site.test/api/share", { method: "POST", body, headers: { "content-type": "application/json" } }));

const card = () =>
  buildPayload({
    filename: "report.docx",
    format: "docx",
    title: "Report",
    headline: "Recovered 1 table.",
    baseline: "Report\nNumbers",
    markdown: "# Report\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n",
    recovered: { headings: 1, tables: 1 },
  });

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("POST /api/share", () => {
  it("signs a complete card, and the page can read it back", async () => {
    const response = await post(JSON.stringify(card()));
    expect(response.status).toBe(200);
    const { token, path } = await response.json();
    expect(path).toBe(`/s/${token}`);
    expect(decodeToken(token, shareSecret())).toEqual(card());
  });

  it.each([
    ["not JSON", "{"],
    ["no counts or baseline (the 500 the share page used to give)", JSON.stringify({ n: "x.pdf", f: "pdf", h: "h", a: ["# x"] })],
    ["a wrong type", JSON.stringify({ ...card(), a: "not a list" })],
    ["a bare array", "[]"],
  ])("answers 400 for %s", async (_label, body) => {
    const response = await post(body);
    expect(response.status).toBe(400);
    expect((await response.json()).code).toBe("bad_request");
  });

  it("refuses with 503 in production when no secret is set, rather than issue an unsigned link", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("SHARE_SECRET", "");
    vi.stubEnv("AUTH_SECRET", "");
    const response = await post(JSON.stringify(card()));
    expect(response.status).toBe(503);
    expect((await response.json()).code).toBe("share_unavailable");
  });

  it("signs with AUTH_SECRET in production when SHARE_SECRET is not set", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("SHARE_SECRET", "");
    vi.stubEnv("AUTH_SECRET", "auth-secret");
    const { token } = await (await post(JSON.stringify(card()))).json();
    expect(decodeToken(token, "auth-secret")).toEqual(card());
  });
});
