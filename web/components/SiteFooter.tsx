import Link from "next/link";
import { BENCHMARK_URL, DOCS_URL, GITHUB, ISSUES_URL, LICENSE_URL } from "@/lib/site";
import { TOOLS } from "@/lib/tools";

const FOOTER_TOOLS = ["markdown-preview", "html-to-markdown", "merge-pdf", "csv-to-markdown", "token-counter", "compress-image"];

/** The one footer: every product and page, one click away. */
export default function SiteFooter() {
  const tools = FOOTER_TOOLS.map((slug) => TOOLS.find((tool) => tool.slug === slug)).filter(
    (tool): tool is (typeof TOOLS)[number] => Boolean(tool),
  );
  return (
    <footer className="site-footer">
      <div className="shell">
        <div className="footer-grid">
          <div className="footer-brand">
            <Link className="wordmark" href="/">
              Papyrus
            </Link>
            <p>Any file. Agent-ready Markdown.</p>
          </div>
          <nav aria-label="Products">
            <h2>Products</h2>
            <ul>
              <li><Link href="/core">Papyrus Core</Link></li>
              <li><Link href="/cloud">Papyrus Cloud</Link></li>
              <li><Link href="/dev">Papyrus Dev</Link></li>
              <li><Link href="/pricing">Pricing</Link></li>
            </ul>
          </nav>
          <nav aria-label="Developers">
            <h2>Developers</h2>
            <ul>
              <li><a href={DOCS_URL}>Docs</a></li>
              <li><Link href="/core#surfaces">MCP server</Link></li>
              <li><Link href="/changelog">Changelog</Link></li>
              <li><a href={GITHUB}>GitHub</a></li>
              <li><a href={ISSUES_URL}>Report an issue</a></li>
            </ul>
          </nav>
          <nav aria-label="Resources">
            <h2>Resources</h2>
            <ul>
              <li><Link href={BENCHMARK_URL}>Benchmark</Link></li>
              <li><Link href="/formats">Formats</Link></li>
              <li><Link href="/#faq">Questions</Link></li>
              <li><Link href="/sponsor">Sponsor</Link></li>
            </ul>
          </nav>
          <nav aria-label="Legal">
            <h2>Legal</h2>
            <ul>
              <li><Link href="/privacy">Privacy</Link></li>
              <li><Link href="/terms">Terms</Link></li>
              <li><Link href="/security">Security</Link></li>
              <li><a href={LICENSE_URL}>License</a></li>
            </ul>
          </nav>
          <nav aria-label="Free tools">
            <h2>Tools</h2>
            <ul>
              {tools.map((tool) => (
                <li key={tool.slug}>
                  <Link href={`/tools/${tool.slug}`}>{tool.title}</Link>
                </li>
              ))}
              <li><Link href="/tools">All tools</Link></li>
            </ul>
          </nav>
        </div>
        <div className="footer-base">
          <span>
            Built by <a href="https://einsteinlabs.ai">Einstein Labs</a>
          </span>
          <span>
            Papyrus Core is <a href={LICENSE_URL}>Apache-2.0</a>. PDF support uses PyMuPDF (AGPL-3.0).
          </span>
        </div>
      </div>
    </footer>
  );
}
