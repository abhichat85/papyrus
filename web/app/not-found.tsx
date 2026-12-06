import type { Metadata } from "next";
import Link from "next/link";
import Ico from "@/components/Ico";
import LinkForm from "@/components/LinkForm";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { CONVERT_HREF } from "@/lib/site";

/**
 * Every 404: an unknown page, a path that is not a link (lib/server/link-fetch.ts
 * `linkFromPath`), a link with nothing behind it, and a share link that does
 * not verify.
 */
export const metadata: Metadata = {
  title: "Page not found — Papyrus",
  robots: { index: false },
};

export default function NotFound() {
  return (
    <>
      <SiteNav />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            Page not found.
            <span className="answer">There is nothing at this address.</span>
          </h1>
          <p className="lede">
            The address may have a typo, or the page has moved. If you put a document link after the site&rsquo;s
            address, nothing was found at that link either.
          </p>
          <div className="actions">
            <Link className="btn btn--large" href={CONVERT_HREF}>
              <Ico name="upload" />
              Convert a file
            </Link>
            <Link className="btn btn--ghost btn--large" href="/tools">
              <Ico name="tools" />
              Free tools
            </Link>
          </div>
        </header>
        <section aria-label="Convert a link">
          <div className="shell band">
            <LinkForm />
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
