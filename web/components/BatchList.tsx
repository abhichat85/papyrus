"use client";

import Ico, { type IconName } from "@/components/Ico";
import { displayNames, statusLabel, type BatchItem } from "@/lib/batch";
import { humanBytes } from "@/lib/markdown";

function iconFor(item: BatchItem): IconName {
  switch (item.status) {
    case "waiting":
      return "waiting";
    case "converting":
      return "converting";
    case "rate_limited":
      return "rateLimited";
    case "done":
      return item.warnings.length > 0 ? "doneWarn" : "done";
    case "failed":
      return "failed";
  }
}

/**
 * The queue, laid on the mat: one row per file, in the order they convert.
 * A row picks the file whose result the output pane shows; a finished file
 * carries its own .md download beside it. A second file of the same name is
 * shown, and said, as "name (2)"; a name cut short keeps its full text on
 * hover.
 */
export default function BatchList({
  items,
  selectedId,
  onSelect,
  onDownload,
}: {
  items: BatchItem[];
  selectedId: string | null;
  onSelect(id: string): void;
  onDownload(item: BatchItem): void;
}) {
  const names = displayNames(items);
  return (
    <ul className="batch" aria-label="Files in this batch">
      {items.map((item) => {
        const name = names.get(item.id) ?? item.name;
        const selected = item.id === selectedId;
        const warned = item.status === "done" && item.warnings.length > 0;
        return (
          <li
            key={item.id}
            className="batch-row"
            data-status={item.status}
            data-warned={warned || undefined}
            data-selected={selected || undefined}
          >
            <button type="button" className="batch-pick" aria-pressed={selected} onClick={() => onSelect(item.id)}>
              <Ico name={iconFor(item)} className="batch-ico" />
              <span className="batch-text">
                <span className="batch-name" title={name}>
                  {name}
                </span>
                <span className="batch-status">
                  {item.status === "failed" && <span className="sr-only">Failed: </span>}
                  {statusLabel(item)}
                  {item.status !== "failed" && <span className="batch-size"> · {humanBytes(item.size)}</span>}
                </span>
                {item.status === "failed" && item.requestId && (
                  <span className="batch-rid">request {item.requestId}</span>
                )}
              </span>
            </button>
            {item.status === "done" && item.result && (
              <button
                type="button"
                className="btn btn--ghost btn--small batch-md"
                onClick={() => onDownload(item)}
                aria-label={`.md — download ${name} as Markdown`}
              >
                <Ico name="download" />
                .md
              </button>
            )}
          </li>
        );
      })}
    </ul>
  );
}
