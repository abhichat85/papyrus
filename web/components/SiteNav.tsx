import Link from "next/link";
import { connection } from "next/server";
import GithubMark from "@/components/GithubMark";
import Ico from "@/components/Ico";
import ProductsMenu from "@/components/ProductsMenu";
import { currentSession } from "@/auth";
import { BENCHMARK_URL, CONVERT_HREF, DOCS_URL, GITHUB } from "@/lib/site";

type Current = "core" | "cloud" | "dev" | "tools" | "pricing" | "convert";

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
  // The nav depends on the visitor's session cookie, so the page renders per
  // request. Without this a page prerendered at build, before AUTH_SECRET is
  // set, would show "Sign in" to a signed-in visitor.
  await connection();
  const [count, session] = await Promise.all([stars(), currentSession()]);
  const signedIn = session !== null;
  const mark = (key: Current) => (current === key ? ("page" as const) : undefined);
  return (
    <nav className="nav" aria-label="Main">
      <div className="shell nav-inner">
        <Link className="wordmark" href="/">
          Papyrus
        </Link>
        <div className="nav-links">
          <ProductsMenu signedIn={signedIn} />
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
          {/* Decided on the server from the session cookie, so there is no flash of "Sign in".
              /dashboard sends a visitor without a session to /signin. */}
          <Link className="nav-signin" href="/dashboard">
            <Ico name={signedIn ? "dev" : "signIn"} />
            {signedIn ? "Dashboard" : "Sign in"}
          </Link>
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
