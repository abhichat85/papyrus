import type { NextConfig } from "next";
import { SITE_PATHS } from "./lib/site-paths";
import { CAPTURE_PATH, posthogHost } from "./lib/analytics";

const nextConfig: NextConfig = {
  // The PostHog project token is public by design (every browser sends it).
  // Vercel suggests renaming a NEXT_PUBLIC_ variable; if it was saved as
  // POSTHOG_PROJECT_TOKEN, expose that one value to the browser here.
  env: {
    NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN:
      process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN || process.env.POSTHOG_PROJECT_TOKEN || "",
  },
  reactStrictMode: true,
  devIndicators: false,
  // PAPYRUS_API_URL and PAPYRUS_MAX_UPLOAD_BYTES are read at request time in
  // the route handlers, not inlined here — inlining would bake the build
  // machine's value into the bundle and make the deployed engine URL
  // impossible to change without a rebuild.

  // strict-origin sends other sites, and our own next page view, only the
  // domain, so a converted address never leaves in a referrer. Analytics
  // sets no referrer of its own (lib/analytics.ts `captureBody`).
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
  //
  // Analytics goes to PostHog through the site's own domain: one fixed path,
  // the capture endpoint and nothing else, so the browser never talks to
  // a third-party host. afterFiles runs before dynamic routes, so the link
  // trick's catch-all page never sees it.
  async rewrites() {
    const source = `/:link((?!${SITE_PATHS}).+)`;
    return {
      beforeFiles: [
        { source, has: [{ type: "query", key: "format", value: "md" }], destination: "/api/link/:link" },
        { source, has: [{ type: "header", key: "accept", value: ".*text/markdown.*" }], destination: "/api/link/:link" },
      ],
      afterFiles: [{ source: CAPTURE_PATH, destination: `${posthogHost(process.env.NEXT_PUBLIC_POSTHOG_HOST)}/i/v0/e/` }],
      fallback: [],
    };
  },
};

export default nextConfig;
