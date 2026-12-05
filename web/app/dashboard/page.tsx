import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { currentAccount } from "@/auth";
import AccessRequestForm from "@/components/dashboard/AccessRequestForm";
import CreateKeyForm from "@/components/dashboard/CreateKeyForm";
import DeleteAccountForm from "@/components/dashboard/DeleteAccountForm";
import Frame from "@/components/Frame";
import Ico from "@/components/Ico";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { ALLOWANCE, MAX_ACTIVE_KEYS, isInvited, latestAccessRequest, listKeys, recentCalls, usageThisMonth } from "@/lib/server/dev";
import { createKeyAction, deleteAccountAction, requestAccessAction, revokeKeyAction, signOutAction } from "./actions";

export const metadata: Metadata = {
  title: "Dashboard — Papyrus Dev",
  robots: { index: false, follow: false },
};

const number = new Intl.NumberFormat("en-US");
const date = new Intl.DateTimeFormat("en-US", { timeZone: "UTC", year: "numeric", month: "short", day: "numeric" });
const time = new Intl.DateTimeFormat("en-US", { timeZone: "UTC", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });

const onDay = (iso: string) => date.format(new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso));
const at = (iso: string) => `${time.format(new Date(iso))} UTC`;

export default async function DashboardPage() {
  await connection();
  const account = await currentAccount();
  if (!account) redirect("/signin");
  // The cookie outlived its account: a route handler signs it out (a page can't set cookies).
  if (account === "gone") redirect("/dashboard/signed-out");
  const userId = account.id;
  const email = account.email;

  const [usage, keys, calls, invited, requested] = await Promise.all([
    usageThisMonth(userId),
    listKeys(userId),
    recentCalls(userId, 20),
    isInvited(email),
    latestAccessRequest(userId),
  ]);
  const share = Math.min(100, Math.round((usage.used / usage.allowance) * 100));
  const open = process.env.PAPYRUS_API_OPEN === "1";

  return (
    <>
      <SiteNav />
      <main>
        <header className="shell pricing-head dash-head">
          <h1 className="display">
            Papyrus Dev
            <span className="answer">Your keys and usage.</span>
          </h1>
          <p className="lede">
            Signed in as <strong>{email ?? account.name ?? "your GitHub account"}</strong>. Papyrus Dev is in private
            beta, on the Free plan: {number.format(ALLOWANCE)} pages a month.
          </p>
          <form action={signOutAction}>
            <button type="submit" className="btn btn--ghost btn--small">
              <Ico name="signOut" />
              Sign out
            </button>
          </form>
        </header>

        <Frame
          id="usage"
          rail="Usage"
          icon="pages"
          title={
            <>
              {number.format(usage.used)} of {number.format(usage.allowance)} pages used this month.
            </>
          }
          lede={<>Your allowance resets on {onDay(usage.resetsOn)} (UTC). Failed calls count no pages.</>}
        >
          <div className="dash-meter" aria-hidden="true">
            <span style={{ width: `${share}%` }} />
          </div>
          <p className="ledger-note">
            {usage.used >= usage.allowance
              ? "You've used this month's pages: calls are refused with 402 until the reset."
              : `${number.format(usage.allowance - usage.used)} pages left. Need more? Ask below.`}
          </p>
        </Frame>

        {/* The tables carry explicit roles: on phones they are restyled as
            blocks, and WebKit drops table semantics from display: block. */}
        <Frame
          id="keys"
          rail="Keys"
          icon="key"
          title="API keys."
          lede={<>Up to {MAX_ACTIVE_KEYS} active keys. Revocation takes effect within 60 seconds.</>}
        >
          {invited ? (
            <CreateKeyForm action={createKeyAction} />
          ) : !email && !open ? (
            <div className="warn dash-note" role="note">
              <p className="warn-head">
                <Ico name="doneWarn" />
                <strong>No verified email on your GitHub account.</strong>
              </p>
              <p>
                Invites are matched on your GitHub account&apos;s verified primary email, and yours has none we can read.
                Verify your primary email on GitHub, then sign out and back in.
              </p>
            </div>
          ) : (
            <div className="warn dash-note" role="note">
              <p className="warn-head">
                <Ico name="lock" />
                <strong>Creating keys needs an invite.</strong>
              </p>
              <p>
                Papyrus Dev is in private beta.{" "}
                {requested
                  ? `We have your access request from ${onDay(requested)}; we'll email you when you're in.`
                  : "Request access below and we'll email you when you're in."}
              </p>
            </div>
          )}

          {keys.length > 0 ? (
            <div className="dtable-wrap">
              <table className="dtable" role="table">
                <caption className="sr-only">Your active API keys</caption>
                <thead role="rowgroup">
                  <tr role="row">
                    <th scope="col" role="columnheader">Name</th>
                    <th scope="col" role="columnheader">Key</th>
                    <th scope="col" role="columnheader">Created</th>
                    <th scope="col" role="columnheader">Last used</th>
                    <th scope="col" role="columnheader">
                      <span className="sr-only">Revoke</span>
                    </th>
                  </tr>
                </thead>
                <tbody role="rowgroup">
                  {keys.map((key) => (
                    <tr key={key.id} role="row">
                      <th scope="row" role="rowheader">{key.name}</th>
                      <td role="cell" data-label="Key">
                        <code>{key.prefix}…</code>
                      </td>
                      <td role="cell" data-label="Created">{onDay(key.createdAt)}</td>
                      <td role="cell" data-label="Last used">{key.lastUsedAt ? at(key.lastUsedAt) : "Never"}</td>
                      <td className="dtable-action" role="cell">
                        <form action={revokeKeyAction}>
                          <input type="hidden" name="keyId" value={key.id} />
                          <button type="submit" className="btn btn--ghost btn--small" aria-label={`Revoke ${key.name}`}>
                            <Ico name="revoke" />
                            Revoke
                          </button>
                        </form>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="ledger-note">No active keys.</p>
          )}
        </Frame>

        <Frame
          id="calls"
          rail="Recent calls"
          icon="status"
          title="Your last 20 calls."
          lede="Numbers and codes only: Papyrus never keeps your file names or what was in them."
        >
          {calls.length > 0 ? (
            <div className="dtable-wrap">
              <table className="dtable dtable--calls" role="table">
                <caption className="sr-only">Your most recent API calls</caption>
                <thead role="rowgroup">
                  <tr role="row">
                    <th scope="col" role="columnheader">Time</th>
                    <th scope="col" role="columnheader">Endpoint</th>
                    <th scope="col" role="columnheader">Format</th>
                    <th scope="col" role="columnheader">Pages</th>
                    <th scope="col" role="columnheader">Status</th>
                    <th scope="col" role="columnheader">Duration</th>
                  </tr>
                </thead>
                <tbody role="rowgroup">
                  {calls.map((call, i) => (
                    <tr key={`${call.at}-${i}`} role="row">
                      <th scope="row" role="rowheader">{at(call.at)}</th>
                      <td role="cell" data-label="Endpoint">
                        <code>{call.endpoint ?? "—"}</code>
                      </td>
                      <td role="cell" data-label="Format">{call.format ?? "—"}</td>
                      <td role="cell" data-label="Pages">{call.pages ?? 0}</td>
                      <td role="cell" data-label="Status">{call.status ?? "—"}</td>
                      <td role="cell" data-label="Duration">{call.durationMs == null ? "—" : `${number.format(call.durationMs)} ms`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="ledger-note">
              No calls yet. Once you have a key, <Link href="/dev#call">make your first call</Link>.
            </p>
          )}
        </Frame>

        <Frame
          id="access"
          rail="Need more?"
          icon="question"
          title={invited ? "Need more pages?" : "Request access."}
          lede={
            invited
              ? "Tell us roughly how many pages a month you expect and what you're building. Paid plans come after the beta."
              : "Tell us roughly how many pages a month you expect and what you're building, and we'll send an invite."
          }
        >
          <AccessRequestForm action={requestAccessAction} email={email ?? ""} submitLabel={invited ? "Ask for more pages" : "Request access"} />
        </Frame>

        <Frame
          id="account"
          rail="Account"
          icon="who"
          title="Delete your account."
          lede="This deletes your account, your keys, your usage records and your GitHub link. It can't be undone."
        >
          <DeleteAccountForm action={deleteAccountAction} />
        </Frame>
      </main>
      <SiteFooter />
    </>
  );
}
