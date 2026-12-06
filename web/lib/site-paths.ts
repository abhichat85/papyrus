/**
 * Every path that belongs to the site itself; anything else may be a link.
 * A regex alternation, spliced into the link trick's rewrite in next.config
 * and tested in site-paths.test.ts. Page names end at `/` or the end of the
 * path, so `privacy.example.com/a.pdf` is still a link.
 */
export const SITE_PATHS =
  "api/|_next/|ingest/|tools(?:/|$)|(?:core|cloud|dev|pricing|convert|formats|benchmark|changelog|privacy|terms|security|sponsor|signin|dashboard)(?:/|$)|s/|sitemap\\.xml|robots\\.txt|llms\\.txt|opengraph-image|favicon\\.ico|icon\\.svg|apple-icon\\.png|samples/";
