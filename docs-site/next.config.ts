import path from "node:path";
import type { NextConfig } from "next";
import { createMDX } from "fumadocs-mdx/next";

// The content is ../docs, outside this app, so Turbopack's root (and file
// tracing) is the repo root. On Vercel, keep "Include files outside the
// root directory" on for the same reason.
const repoRoot = path.join(__dirname, "..");

const config: NextConfig = {
  reactStrictMode: true,
  devIndicators: false,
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
  async redirects() {
    return [{ source: "/", destination: "/quickstart", permanent: false }];
  },
  async rewrites() {
    return [{ source: "/:path*.md", destination: "/llms.mdx/:path*.md" }];
  },
};

export default createMDX()(config);
