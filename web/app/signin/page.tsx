import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { currentSession, signIn } from "@/auth";
import ClearStaleHint from "@/components/ClearStaleHint";
import GithubMark from "@/components/GithubMark";
import Ico from "@/components/Ico";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { signInConfigured } from "@/lib/server/auth-setup";

export const metadata: Metadata = {
  title: "Sign in — Papyrus Dev",
  description: "Sign in to Papyrus Dev with GitHub to request access to the private beta.",
  robots: { index: false, follow: true },
};

async function continueWithGitHub() {
  "use server";
  if (!signInConfigured()) redirect("/signin");
  await signIn("github", { redirectTo: "/dashboard" });
}

export default async function SignInPage({ searchParams }: { searchParams: Promise<{ error?: string | string[] }> }) {
  // Whether sign-in is set up is read per request, never baked in at build.
  await connection();
  if (await currentSession()) redirect("/dashboard");
  const configured = signInConfigured();
  const { error } = await searchParams;

  return (
    <>
      <SiteNav />
      <ClearStaleHint />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            Sign in to Papyrus Dev
            <span className="answer">with your GitHub account.</span>
          </h1>
          <p className="lede">
            Papyrus Dev is in private beta. Sign in to request access; once you are invited, you can create API keys
            and see your usage.
          </p>
        </header>

        <section className="signin" aria-label="Sign in">
          <div className="shell band">
            {configured && error ? (
              <div className="warn" role="alert">
                <p className="warn-head">
                  <Ico name="doneWarn" />
                  Sign-in didn&apos;t finish. Please try again.
                </p>
              </div>
            ) : null}

            {configured ? (
              <form action={continueWithGitHub}>
                <button type="submit" className="btn btn--large">
                  <GithubMark />
                  Continue with GitHub
                </button>
              </form>
            ) : (
              <div className="warn signin-off">
                <p className="warn-head">
                  <Ico name="lock" />
                  <strong>Sign-in isn&apos;t configured here.</strong>
                </p>
                <p>
                  This copy of the site has no GitHub sign-in or database set up, so there is nothing to sign in to. The
                  converter and the free tools work without an account.
                </p>
              </div>
            )}

            <p className="signin-fine">
              By signing in you agree to the <Link href="/terms">Terms</Link>. <Link href="/privacy">Privacy</Link> says
              what a Papyrus Dev account holds.
            </p>
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
