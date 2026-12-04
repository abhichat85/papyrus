import Link from "next/link";

type Product = "core" | "cloud" | "dev";

const ROWS: [string, string, string, string][] = [
  ["Who runs it", "You, on your machine or server", "We do, in your browser", "We do, behind your API key"],
  ["How you use it", "CLI, Python, MCP server, Docker, HTTP", "Drop a file, paste a link, free tools", "HTTPS calls from any language"],
  ["File size", "50 MB (you can raise it)", "4 MB", "10 MB on the Free plan"],
  ["PDF pages", "2,000 (you can raise it)", "First 40 pages", "50 per document on the Free plan"],
  ["Scanned pages (OCR)", "Yes, with the OCR extra", "Not yet", "Not yet"],
  ["What happens to your file", "Never leaves your machine", "Converted in memory, never stored", "Converted in memory, never stored"],
  ["Cost", "Free, forever", "Free", "Free in the beta; paid plans later"],
  ["Status", "Open source, Apache-2.0", "Live", "Invite-only beta"],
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
                {current === key ? name : <Link href={href}>{name}</Link>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map(([label, ...cells]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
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
