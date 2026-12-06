/**
 * Response headers for every docs page (next.config.ts `headers()`), the
 * same baseline as the web site: no MIME sniffing; other sites get only the
 * domain as the referrer; no page may be framed.
 */
export const SECURITY_HEADERS: { key: string; value: string }[] = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin" },
  { key: "X-Frame-Options", value: "DENY" },
];
