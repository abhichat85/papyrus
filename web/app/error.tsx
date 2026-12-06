"use client";

import Link from "next/link";
import { useEffect } from "react";
import Ico from "@/components/Ico";
import SiteFooter from "@/components/SiteFooter";
import SiteNavBar from "@/components/SiteNavBar";
import { CONVERT_HREF } from "@/lib/site";

/**
 * A page that failed while rendering. Client-side, as Next requires, so it
 * uses the synchronous nav bar (no star count). The digest is the id the
 * server logged the error under, the one thing worth quoting in a report.
 */
export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <>
      <title>Something went wrong — Papyrus</title>
      <SiteNavBar />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            Something went wrong.
            <span className="answer">This page did not load.</span>
          </h1>
          <p className="lede">Try again in a moment. The converter and the free tools are a click away.</p>
          <div className="actions">
            <button type="button" className="btn btn--large" onClick={reset}>
              Try again
            </button>
            <Link className="btn btn--ghost btn--large" href={CONVERT_HREF}>
              <Ico name="upload" />
              Convert a file
            </Link>
          </div>
          {error.digest && <p className="warn-rid">reference {error.digest}</p>}
        </header>
      </main>
      <SiteFooter />
    </>
  );
}
