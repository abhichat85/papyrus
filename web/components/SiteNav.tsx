import Link from "next/link";
import ProductsMenu from "@/components/ProductsMenu";
import { BENCHMARK_URL, CONVERT_HREF, DOCS_URL, GITHUB } from "@/lib/site";

type Current = "core" | "cloud" | "dev" | "tools" | "pricing";

/** GitHub stars, cached for an hour. Hidden while there are none to show. */
async function stars(): Promise<number | null> {
  try {
    const response = await fetch("https://api.github.com/repos/abhichat85/papyrus", {
      headers: { accept: "application/vnd.github+json" },
      next: { revalidate: 3600 },
    });
    if (!response.ok) return null;
    const count = (await response.json()).stargazers_count;
    return typeof count === "number" && count > 0 ? count : null;
  } catch {
    return null;
  }
}

function compact(n: number): string {
  return n >= 1000 ? `${(n / 1000).toFixed(n >= 10_000 ? 0 : 1)}k` : String(n);
}

/** The one navigation bar, the same on every page. */
export default async function SiteNav({ current }: { current?: Current }) {
  const count = await stars();
  const mark = (key: Current) => (current === key ? ("page" as const) : undefined);
  return (
    <nav className="nav" aria-label="Main">
      <div className="shell nav-inner">
        <Link className="wordmark" href="/">
          Papyrus
        </Link>
        <div className="nav-links">
          <ProductsMenu />
          <Link href="/tools" className="hide-sm" aria-current={mark("tools")}>
            Tools
          </Link>
          <a href={DOCS_URL} className="optional">
            Docs
          </a>
          <Link href="/pricing" aria-current={mark("pricing")}>
            Pricing
          </Link>
          <a href={BENCHMARK_URL} className="optional">
            Benchmark
          </a>
        </div>
        <div className="nav-end">
          <a className="gh" href={GITHUB} aria-label={count ? `GitHub, ${count} stars` : "GitHub"}>
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
              <path
                fill="currentColor"
                d="M8 .2a8 8 0 0 0-2.53 15.59c.4.07.55-.17.55-.38v-1.33c-2.23.48-2.7-1.07-2.7-1.07-.36-.92-.89-1.17-.89-1.17-.73-.5.06-.49.06-.49.8.06 1.23.83 1.23.83.71 1.23 1.88.87 2.33.67.07-.52.28-.87.5-1.07-1.78-.2-3.65-.89-3.65-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.03 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.28.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48v2.2c0 .21.15.46.55.38A8 8 0 0 0 8 .2Z"
              />
            </svg>
            <span className="optional">GitHub</span>
            {count ? <span className="gh-count">{compact(count)}</span> : null}
          </a>
          <Link className="btn btn--small nav-convert" href={CONVERT_HREF}>
            <span className="nav-convert-long">Convert a file</span>
            <span className="nav-convert-short">Convert</span>
          </Link>
        </div>
      </div>
    </nav>
  );
}
