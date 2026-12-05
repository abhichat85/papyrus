import type { NextConfig } from "next";
import { SITE_PATHS } from "./lib/site-paths";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  devIndicators: false,
  // PAPYRUS_API_URL and PAPYRUS_MAX_UPLOAD_BYTES are read at request time in
  // the route handlers, not inlined here — inlining would bake the build
  // machine's value into the bundle and make the deployed engine URL
  // impossible to change without a rebuild.

  // Vercel's analytics script reports `document.referrer`, which `beforeSend`
  // cannot rewrite. strict-origin sends other sites, and our own next page
  // view, only the domain, so a converted address never leaves in a referrer.
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Referrer-Policy", value: "strict-origin" },
          { key: "X-Content-Type-Options", value: "nosniff" },
        ],
      },
    ];
  },

  // The link trick's plain-Markdown mode: `/<link>?format=md`, or any
  // request for text/markdown, is answered by the raw route instead of
  // the page.
  async rewrites() {
    const source = `/:link((?!${SITE_PATHS}).+)`;
    return {
      beforeFiles: [
        { source, has: [{ type: "query", key: "format", value: "md" }], destination: "/api/link/:link" },
        { source, has: [{ type: "header", key: "accept", value: ".*text/markdown.*" }], destination: "/api/link/:link" },
      ],
    };
  },
};

export default nextConfig;
