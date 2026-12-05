/** The docs site's own origin, for absolute URLs (sitemap, llms.txt, canonicals). */
export const SITE_URL = (process.env.SITE_URL ?? "https://papyrus-docs.vercel.app").replace(/\/$/, "");

/** The Papyrus web site (converter, product pages, changelog). */
export const WEB_URL = (process.env.NEXT_PUBLIC_WEB_URL ?? "https://papyrus-web.vercel.app").replace(/\/$/, "");

export const GITHUB = "https://github.com/abhichat85/papyrus";
