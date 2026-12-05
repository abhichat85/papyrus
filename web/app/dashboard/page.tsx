import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { currentSession, signOut } from "@/auth";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";

// PLACEHOLDER (stage 3b Task 6): only the sign-in guard is real. Task 7
// replaces this page with the dashboard (usage, keys, recent calls, access
// requests); keep the guard: no session, or sign-in not configured → /signin.

export const metadata: Metadata = {
  title: "Dashboard — Papyrus Dev",
  robots: { index: false, follow: false },
};

async function signOutNow() {
  "use server";
  await signOut({ redirectTo: "/" });
}

export default async function DashboardPage() {
  await connection();
  const session = await currentSession();
  if (!session) redirect("/signin");

  return (
    <>
      <SiteNav />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            Papyrus Dev
            <span className="answer">You&apos;re signed in.</span>
          </h1>
          <p className="lede">The dashboard is on its way: keys, usage and access requests will appear here.</p>
          <form action={signOutNow}>
            <button type="submit" className="btn btn--ghost">
              Sign out
            </button>
          </form>
        </header>
      </main>
      <SiteFooter />
    </>
  );
}
