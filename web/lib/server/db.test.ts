import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe("sql", () => {
  it("can be imported without DATABASE_URL, so pages that never query still build", async () => {
    vi.stubEnv("DATABASE_URL", "");
    await expect(import("./db")).resolves.toHaveProperty("sql");
  });

  it("throws a clear error naming DATABASE_URL when used without it", async () => {
    vi.stubEnv("DATABASE_URL", "");
    const { sql } = await import("./db");
    expect(() => sql.query("select 1")).toThrow(/DATABASE_URL/);
  });

  it("never puts the database address in that error", async () => {
    vi.stubEnv("DATABASE_URL", "   ");
    const { sql } = await import("./db");
    expect(() => sql.query("select 1")).toThrow("DATABASE_URL is not set");
  });

  it("is a Neon pool once DATABASE_URL is set, and connects only when queried", async () => {
    vi.stubEnv("DATABASE_URL", "postgresql://user:secret@127.0.0.1:9/papyrus");
    const { sql } = await import("./db");
    expect(typeof sql.query).toBe("function");
    expect(typeof sql.connect).toBe("function");
    // No client has been opened: nothing touched the network.
    expect(sql.totalCount).toBe(0);
  });
});

describe("routeThroughLocalProxy (tests only)", () => {
  it("does nothing unless PAPYRUS_DB_WS_PROXY is set, as in production", async () => {
    const { routeThroughLocalProxy } = await import("./db");
    expect(routeThroughLocalProxy({})).toBe(false);
    expect(routeThroughLocalProxy({ PAPYRUS_DB_WS_PROXY: "  " })).toBe(false);
  });

  it("accepts only a loopback address, so database traffic never crosses a network unencrypted", async () => {
    const { routeThroughLocalProxy } = await import("./db");
    for (const value of ["db.example.com:443", "10.0.0.5:5433", "127.0.0.1", "127.0.0.1.evil.com:80"]) {
      expect(() => routeThroughLocalProxy({ PAPYRUS_DB_WS_PROXY: value }), value).toThrow(/loopback/);
    }
    expect(routeThroughLocalProxy({ PAPYRUS_DB_WS_PROXY: "127.0.0.1:54330" })).toBe(true);
  });
});

// ── The import boundary ──────────────────────────────────────────────
// The database pool and the auth config hold secrets and a driver; no
// client component may reach them, directly or through another module.

const WEB = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const SKIP = new Set(["node_modules", ".next", "e2e", "test-results", "playwright-report"]);

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    if (SKIP.has(name)) return [];
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sources(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

function resolveImport(from: string, spec: string): string | null {
  let base: string;
  if (spec.startsWith("@/")) base = join(WEB, spec.slice(2));
  else if (spec.startsWith(".")) base = resolve(dirname(from), spec);
  else return null;
  for (const candidate of [base, `${base}.ts`, `${base}.tsx`, join(base, "index.ts"), join(base, "index.tsx")]) {
    if (existsSync(candidate) && statSync(candidate).isFile()) return candidate;
  }
  return null;
}

function imports(file: string): string[] {
  const text = readFileSync(file, "utf8");
  const specs = [...text.matchAll(/(?:import|export)\s[^;]*?from\s+["']([^"']+)["']|import\s*\(\s*["']([^"']+)["']\s*\)|import\s+["']([^"']+)["']/g)];
  return specs.map((m) => m[1] ?? m[2] ?? m[3]).flatMap((spec) => resolveImport(file, spec) ?? []);
}

const isClient = (file: string) => /^\s*(?:\/\/[^\n]*\n\s*)*["']use client["']/.test(readFileSync(file, "utf8"));
const isServerOnly = (file: string) => {
  const rel = relative(WEB, file);
  return rel.startsWith("lib/server/") || rel === "auth.ts";
};

describe("the import boundary", () => {
  const all = sources(WEB);

  it("finds the client components it guards", () => {
    expect(all.filter(isClient).length).toBeGreaterThan(3);
  });

  it("db.ts and auth.ts are marked server-only", () => {
    for (const file of ["lib/server/db.ts", "auth.ts"]) {
      expect(readFileSync(join(WEB, file), "utf8"), file).toMatch(/^import "server-only";$/m);
    }
  });

  it("no client component reaches lib/server or auth.ts, even indirectly", () => {
    const leaks: string[] = [];
    for (const entry of all.filter(isClient)) {
      const seen = new Set<string>([entry]);
      const queue = [entry];
      while (queue.length) {
        const file = queue.shift()!;
        for (const next of imports(file)) {
          if (seen.has(next)) continue;
          seen.add(next);
          if (isServerOnly(next)) leaks.push(`${relative(WEB, entry)} → ${relative(WEB, next)}`);
          else queue.push(next);
        }
      }
    }
    expect(leaks).toEqual([]);
  });
});
