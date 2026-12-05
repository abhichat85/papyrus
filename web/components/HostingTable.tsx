import Link from "next/link";
import Ico, { type IconName } from "@/components/Ico";
import { CORE_FILE_LABEL, CORE_PDF_PAGES_LABEL, HOSTED_FILE_LABEL, HOSTED_PDF_PAGES } from "@/lib/limits";
import { FREE_DOC_PAGES, FREE_FILE_LABEL } from "@/lib/plans";

type Product = "core" | "cloud" | "dev";

const ROWS: [string, IconName, string, string, string][] = [
  ["Who runs it", "who", "You, on your machine or server", "We do, in your browser", "We do, behind your API key"],
  ["How you use it", "cli", "CLI, Python, MCP server, Docker, HTTP", "Drop a file, paste a link, free tools", "HTTPS calls from any language"],
  ["File size", "size", `${CORE_FILE_LABEL} (you can raise it)`, HOSTED_FILE_LABEL, `${FREE_FILE_LABEL} on the Free plan`],
  ["PDF pages", "pages", `${CORE_PDF_PAGES_LABEL} (you can raise it)`, `First ${HOSTED_PDF_PAGES} pages`, `${FREE_DOC_PAGES} per document on the Free plan`],
  ["Scanned pages (OCR)", "scan", "Yes, with the OCR extra", "Not yet", "Not yet"],
  ["What happens to your file", "privacy", "Never leaves your machine", "Converted in memory, never stored", "Converted in memory, never stored"],
  ["Cost", "cost", "Free, forever", "Free", "Free in the beta; paid plans coming"],
  ["Status", "status", "Open source, Apache-2.0", "Live", "Private beta, request access"],
];

const COLUMNS: [Product, string, string][] = [
  ["core", "Papyrus Core", "/core"],
  ["cloud", "Papyrus Cloud", "/cloud"],
  ["dev", "Papyrus Dev", "/dev"],
];

/** Self-hosted or hosted, side by side, with the page's own product marked. */
export default function HostingTable({ current }: { current?: Product }) {
  return (
    <div className="htable-wrap">
      <table className="htable">
        <caption className="sr-only">Papyrus Core, Cloud and Dev compared</caption>
        <thead>
          <tr>
            <th scope="col"><span className="sr-only">Compare</span></th>
            {COLUMNS.map(([key, name, href]) => (
              <th scope="col" key={key} data-current={current === key ? "true" : undefined}>
                {current === key ? (
                  <span className="with-ico">
                    <Ico name={key} />
                    {name}
                  </span>
                ) : (
                  <Link className="with-ico" href={href}>
                    <Ico name={key} />
                    {name}
                  </Link>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map(([label, icon, ...cells]) => (
            <tr key={label}>
              <th scope="row">
                <span className="with-ico">
                  <Ico name={icon} />
                  {label}
                </span>
              </th>
              {cells.map((cell, i) => (
                <td key={i} data-label={COLUMNS[i]?.[1]} data-current={current === COLUMNS[i]?.[0] ? "true" : undefined}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
