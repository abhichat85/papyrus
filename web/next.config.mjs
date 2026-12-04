/** @type {import('next').NextConfig} */

// Every path that belongs to the site itself; anything else may be a link.
const SITE_PATHS = "api/|_next/|tools(?:/|$)|(?:core|cloud|dev|pricing)(?:/|$)|s/|sitemap\\.xml|robots\\.txt|opengraph-image|favicon\\.ico|samples/";

const nextConfig = {
  reactStrictMode: true,
  devIndicators: false,
  // PAPYRUS_API_URL and PAPYRUS_MAX_UPLOAD_BYTES are read at request time in
  // the route handlers, not inlined here — inlining would bake the build
  // machine's value into the bundle and make the deployed engine URL
  // impossible to change without a rebuild.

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
