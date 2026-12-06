"use client";

import "./globals.css";

/**
 * The last resort, for an error in the root layout itself: it replaces the
 * whole document, so it brings its own <html> and stylesheet and nothing
 * that could fail again.
 */
export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <html lang="en" data-theme="light">
      <body>
        <title>Something went wrong — Papyrus</title>
        <main className="shell pricing-head">
          <h1 className="display">Something went wrong.</h1>
          <p className="lede">The site could not load this page. Try again in a moment.</p>
          <div className="actions">
            <button type="button" className="btn btn--large" onClick={reset}>
              Try again
            </button>
            {/* A plain link: a full page load, in case the client app is what failed. */}
            {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
            <a className="btn btn--ghost btn--large" href="/convert">
              Back to the converter
            </a>
          </div>
        </main>
      </body>
    </html>
  );
}
