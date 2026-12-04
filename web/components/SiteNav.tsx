import Link from "next/link";

/** The nav for pages other than the home page, which keeps its own anchors. */
export default function SiteNav({ current }: { current?: "tools" }) {
  return (
    <nav className="nav">
      <div className="shell nav-inner">
        <Link className="wordmark" href="/">
          Papyrus
          <span className="wordmark-version">v0.1</span>
        </Link>
        <div className="nav-links">
          <Link href="/tools" aria-current={current === "tools" ? "page" : undefined}>
            Free tools
          </Link>
          <Link href="/#top">Converter</Link>
          <Link href="/#mcp" className="optional">
            MCP
          </Link>
          <a href="https://github.com/abhichat85/papyrus" className="optional">
            GitHub
          </a>
        </div>
      </div>
    </nav>
  );
}
