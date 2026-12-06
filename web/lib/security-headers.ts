/**
 * Response headers for every path (next.config.ts `headers()`).
 *
 * The Content-Security-Policy is written for what the site actually loads:
 * its own scripts, styles and self-hosted fonts; Next's inline bootstrap
 * scripts and React's inline styles (hence 'unsafe-inline' without nonces,
 * which would make every page dynamic); images from the page itself, data:
 * and blob: URLs (the image tools' previews) and https: (pictures in the
 * Markdown preview tool and GitHub avatars); requests only to its own origin
 * (analytics goes through /ingest). No workers, WebAssembly, plugins or
 * frames are used. Sign-in posts to the site and is redirected to GitHub,
 * so form-action allows github.com. Development adds 'unsafe-eval', which
 * React's dev build needs.
 */

export type Header = { key: string; value: string };

export function contentSecurityPolicy(dev = false): string {
  return [
    "default-src 'self'",
    `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob: https:",
    "font-src 'self' data:",
    "connect-src 'self'",
    "frame-src 'none'",
    "frame-ancestors 'none'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self' https://github.com",
  ].join("; ");
}

/**
 * strict-origin sends other sites, and our own next page view, only the
 * domain, so a converted address never leaves in a referrer. Analytics
 * sets no referrer of its own (lib/analytics.ts `captureBody`). No page may
 * be framed (clickjacking): X-Frame-Options for older browsers,
 * frame-ancestors for the rest.
 */
export function securityHeaders(dev = false): Header[] {
  return [
    { key: "Referrer-Policy", value: "strict-origin" },
    { key: "X-Content-Type-Options", value: "nosniff" },
    { key: "X-Frame-Options", value: "DENY" },
    { key: "Content-Security-Policy", value: contentSecurityPolicy(dev) },
  ];
}
