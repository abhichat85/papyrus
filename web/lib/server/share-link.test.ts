import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { buildPayload } from "@/lib/share";
import { decodeToken, shareSecret } from "@/lib/server/share-token";
import { sharePath } from "./share-link";

/** What /v1/convert answers with, trimmed to the fields a card uses. */
const conversion = () => ({
  filename: "report.docx",
  format: "docx",
  title: "Report",
  headline: "Recovered 1 table.",
  baseline: "Report\nNumbers",
  markdown: "# Report\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n",
  recovered: { headings: 1, tables: 1 },
  word_count: 6,
});

const token = (path: string | null) => {
  expect(path).toMatch(/^\/s\/[^/]+$/);
  return path!.slice(3);
};

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("sharePath", () => {
  it("signs the card for a conversion, and the share page reads it back", () => {
    const answer = conversion();
    const payload = decodeToken(token(sharePath(answer)), shareSecret());
    expect(payload).toEqual(buildPayload(answer));
  });

  it("falls back to the stock headline and drops counts that are not numbers", () => {
    const payload = decodeToken(
      token(sharePath({ ...conversion(), headline: "", recovered: { headings: "2", tables: 3 } })),
      shareSecret(),
    );
    expect(payload?.h).toBe("Structure preserved, provenance attached.");
    expect(payload?.r).toEqual([0, 3, 0, 0, 0, 0]);
  });

  it.each([
    ["no Markdown", { ...conversion(), markdown: undefined }],
    ["no file name", { ...conversion(), filename: 42 }],
  ])("makes no link for an answer with %s", (_label, answer) => {
    expect(sharePath(answer)).toBeNull();
  });

  it("makes no link in production when no secret is set, rather than an unsigned one", () => {
    expect(sharePath(conversion(), { NODE_ENV: "production" })).toBeNull();
  });

  it("signs with AUTH_SECRET in production when SHARE_SECRET is not set", () => {
    const env = { NODE_ENV: "production", AUTH_SECRET: "auth-secret" };
    expect(decodeToken(token(sharePath(conversion(), env)), "auth-secret")).not.toBeNull();
  });
});

describe("who can sign", () => {
  // Anyone who can get a card signed can put their own words on a
  // Papyrus-branded page. Only the conversion path may sign, from the
  // engine's answer; a route that signs a posted card must not come back.
  it("only lib/server/share-link.ts calls encodeToken", () => {
    const root = join(__dirname, "..", "..");
    const callers: string[] = [];
    const walk = (dir: string) => {
      for (const name of readdirSync(dir)) {
        if (name === "node_modules" || name.startsWith(".")) continue;
        const path = join(dir, name);
        if (statSync(path).isDirectory()) walk(path);
        else if (/\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) && /encodeToken\(/.test(readFileSync(path, "utf8"))) {
          callers.push(relative(root, path));
        }
      }
    };
    for (const dir of ["app", "components", "lib"]) walk(join(root, dir));
    expect(callers.sort()).toEqual(["lib/server/share-link.ts", "lib/server/share-token.ts"]);
  });
});
