import type { Metadata } from "next";
import DocBody from "@/components/DocBody";
import Frame from "@/components/Frame";
import Ico from "@/components/Ico";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { linkBaseFor, readContent, splitTitle } from "@/lib/content";
import {
  CORE_FILE_LABEL,
  CORE_PDF_PAGES_LABEL,
  HOSTED_ARCHIVE_MEMBERS,
  HOSTED_FILE_LABEL,
  HOSTED_PDF_PAGES,
  HOSTED_RATE_PER_MINUTE,
  HOSTED_SECONDS,
  HOSTED_ARCHIVE_LABEL,
} from "@/lib/limits";
import { GITHUB } from "@/lib/site";

export const metadata: Metadata = {
  title: "Security — Papyrus",
  description:
    "How to report a vulnerability, what is in scope, the limits Papyrus enforces on every file, and how links are fetched safely.",
  alternates: { canonical: "/security" },
};

// Engine column: Limits defaults in src/papyrus/config.py.
// Hosted column: the settings in deploy/cloudrun.sh (Papyrus Cloud's demo).
const LIMITS: [string, string, string, string][] = [
  ["PAPYRUS_MAX_FILE_BYTES", "File size", CORE_FILE_LABEL, HOSTED_FILE_LABEL],
  ["PAPYRUS_MAX_PDF_PAGES", "PDF pages", CORE_PDF_PAGES_LABEL, String(HOSTED_PDF_PAGES)],
  ["PAPYRUS_MAX_SECONDS", "Time for one conversion", "none", `${HOSTED_SECONDS} seconds`],
  ["PAPYRUS_MAX_ARCHIVE_MEMBERS", "Files in an archive", "500", String(HOSTED_ARCHIVE_MEMBERS)],
  ["PAPYRUS_MAX_ARCHIVE_BYTES", "Archive size once unpacked", "400 MB", HOSTED_ARCHIVE_LABEL],
  ["PAPYRUS_MAX_ARCHIVE_RATIO", "Archive expansion ratio", "200 to 1", "200 to 1"],
  ["PAPYRUS_MAX_SLIDES", "Slides", "1,000", "1,000"],
  ["PAPYRUS_MAX_SHEET_ROWS", "Spreadsheet rows per sheet", "20,000", "20,000"],
  ["PAPYRUS_MAX_SHEET_COLS", "Spreadsheet columns per sheet", "256", "256"],
  ["PAPYRUS_MAX_TABLE_CELLS", "Cells in one table", "1,000,000", "1,000,000"],
  ["PAPYRUS_MAX_CSV_ROWS", "CSV rows", "50,000", "50,000"],
  ["PAPYRUS_MAX_ASSETS", "Extracted images", "500", "500"],
  ["(fixed)", "Nesting depth, archives in archives", "3", "3"],
  ["PAPYRUS_RATE_LIMIT_PER_MINUTE", "Requests per visitor, per minute (about; counted on each server)", "off", String(HOSTED_RATE_PER_MINUTE)],
];

const FETCH: [string, string][] = [
  ["Only http and https", "On the standard ports, 80 and 443."],
  [
    "Only public addresses",
    "Every address a name resolves to must be public. Loopback, private, link-local, cloud-metadata, carrier-grade NAT, multicast and reserved ranges are refused, IPv4 and IPv6 alike.",
  ],
  [
    "Checked where it connects",
    "The check runs inside the DNS lookup the connection itself uses, so a name cannot pass and then resolve somewhere else (DNS rebinding).",
  ],
  ["Three redirects at most", "Each one is checked again."],
  ["Capped size and time", "By default 25 MB (the hosted site may set a lower ceiling), enforced while streaming, and 15 seconds for the whole fetch."],
  ["Nothing carried along", "No cookies or credentials, and an honest User-Agent that names Papyrus."],
  ["Only documents Papyrus converts", "Other content types are refused."],
];

export default function SecurityPage() {
  const policy = splitTitle(readContent("SECURITY"));
  return (
    <>
      <SiteNav />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            Treat every file as hostile.
            <span className="answer">Report what breaks.</span>
          </h1>
          <p className="lede">
            Papyrus never runs what it reads, enforces ceilings on every input, and keeps uploads out of storage. Found
            a hole? Report it privately.
          </p>
          <p className="lede">
            <a className="btn" href={`${GITHUB}/security/advisories/new`}>
              <Ico name="lock" />
              Report a vulnerability
            </a>
          </p>
        </header>

        <Frame rail="Policy" icon="lock" title={policy.title}>
          <DocBody markdown={policy.body} linkBase={linkBaseFor("SECURITY")} />
        </Frame>

        <Frame
          rail="Limits"
          icon="benchmark"
          tone="sunk"
          title="The ceilings on every file."
          lede="Papyrus Core enforces these by default and you can change each one. The hosted column is Papyrus Cloud's demo, which sets tighter ones."
        >
          <div className="htable-wrap">
            <table className="htable">
              <thead>
                <tr>
                  <th>Limit</th>
                  <th>Core default</th>
                  <th>Hosted demo</th>
                </tr>
              </thead>
              <tbody>
                {LIMITS.map(([key, label, core, hosted]) => (
                  <tr key={key + label}>
                    <th scope="row">
                      {label}
                      <br />
                      <code>{key}</code>
                    </th>
                    <td data-label="Core default">{core}</td>
                    <td data-label="Hosted demo">{hosted}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="ledger-note">
            When the time budget runs out, PDFs stop at the page they reached and archives at the file they reached,
            and the result says so.
          </p>
        </Frame>

        <Frame
          rail="Link fetching"
          icon="privacy"
          title="Fetching a link, safely."
          lede="Papyrus Cloud can convert a public link. A stranger chooses the address, so the fetcher can only reach the public internet."
        >
          <div className="qa">
            {FETCH.map(([lead, text]) => (
              <div key={lead}>
                <h3>
                  <Ico name="check" />
                  {lead}
                </h3>
                <p>{text}</p>
              </div>
            ))}
          </div>
        </Frame>
      </main>
      <SiteFooter />
    </>
  );
}
