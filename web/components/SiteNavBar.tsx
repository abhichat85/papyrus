import Link from "next/link";
import GithubMark from "@/components/GithubMark";
import Ico from "@/components/Ico";
import NavAccountLink from "@/components/NavAccountLink";
import ProductsMenu from "@/components/ProductsMenu";
import { BENCHMARK_URL, CONVERT_HREF, DOCS_URL, GITHUB } from "@/lib/site";

export type NavCurrent = "core" | "cloud" | "dev" | "tools" | "pricing" | "convert";

function compact(n: number): string {
  return n >= 1000 ? `${(n / 1000).toFixed(n >= 10_000 ? 0 : 1)}k` : String(n);
}

/**
 * The one navigation bar, the same on every page. Synchronous, so a client
 * component (the error page) can render it too; SiteNav adds the star count.
 */
export default function SiteNavBar({ current, count }: { current?: NavCurrent; count?: number | null }) {
  const mark = (key: NavCurrent) => (current === key ? ("page" as const) : undefined);
  return (
    <nav className="nav" aria-label="Main">
      <div className="shell nav-inner">
        <Link className="wordmark" href="/">
          Papyrus
        </Link>
        <div className="nav-links">
          <ProductsMenu />
          <Link href="/tools" className="hide-sm" aria-current={mark("tools")}>
            <Ico name="tools" />
            Tools
          </Link>
          <a href={DOCS_URL} className="optional">
            <Ico name="docs" />
            Docs
          </a>
          <Link href="/pricing" aria-current={mark("pricing")}>
            <Ico name="pricing" />
            Pricing
          </Link>
          <Link href={BENCHMARK_URL} className="optional">
            <Ico name="benchmark" />
            Benchmark
          </Link>
        </div>
        <div className="nav-end">
          <a className="gh" href={GITHUB} aria-label={count ? `GitHub, ${count} stars` : "GitHub"}>
            <GithubMark className="gh-mark" />
            <span className="optional">GitHub</span>
            {count ? <span className="gh-count">{compact(count)}</span> : null}
          </a>
          {/* Papyrus Dev's sign-in, "Dashboard" once the hint cookie says so (client-side, so pages stay static);
              /dashboard sends a visitor without a session to /signin. */}
          <NavAccountLink />
          <Link className="btn btn--small nav-convert" href={CONVERT_HREF} aria-current={mark("convert")}>
            <Ico name="upload" />
            <span className="nav-convert-long">Convert a file</span>
            <span className="nav-convert-short">Convert</span>
          </Link>
        </div>
      </div>
    </nav>
  );
}
