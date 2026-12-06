import path from "node:path";
import type { NextConfig } from "next";
import { createMDX } from "fumadocs-mdx/next";
import { CAPTURE_PATH, posthogHost } from "./lib/analytics";
import { SECURITY_HEADERS } from "./lib/security-headers";

// The content is ../docs, outside this app, so Turbopack's root (and file
// tracing) is the repo root. On Vercel, keep "Include files outside the
// root directory" on for the same reason.
const repoRoot = path.join(__dirname, "..");

const config: NextConfig = {
  // The PostHog project token is public by design (every browser sends it).
  // Vercel suggests renaming a NEXT_PUBLIC_ variable; if it was saved as
  // POSTHOG_PROJECT_TOKEN, expose that one value to the browser here.
  env: {
    NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN:
      process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN || process.env.POSTHOG_PROJECT_TOKEN || "",
  },
  reactStrictMode: true,
  devIndicators: false,
  poweredByHeader: false,
  turbopack: {
    root: repoRoot,
    // The compiled pages live in ../docs, where there is no node_modules;
    // the one runtime import Fumadocs adds to them resolves from this app.
    resolveAlias: {
      "fumadocs-core/server": {
        browser: "./node_modules/fumadocs-core/dist/server.browser.js",
        default: "./node_modules/fumadocs-core/dist/server.js",
      },
    },
  },
  outputFileTracingRoot: repoRoot,
  // nosniff, Referrer-Policy: strict-origin and no framing (lib/security-headers.ts).
  async headers() {
    return [{ source: "/:path*", headers: SECURITY_HEADERS }];
  },
  // Analytics goes to PostHog through this site's own domain: the capture
  // endpoint only (lib/analytics.ts).
  async rewrites() {
    return [
      { source: "/:path*.md", destination: "/llms.mdx/:path*.md" },
      { source: CAPTURE_PATH, destination: `${posthogHost(process.env.NEXT_PUBLIC_POSTHOG_HOST)}/i/v0/e/` },
    ];
  },
};

export default createMDX()(config);
