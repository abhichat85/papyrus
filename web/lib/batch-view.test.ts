import { describe, expect, it } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import BatchList from "@/components/BatchList";
import {
  abortableSleep,
  announcements,
  batchSummary,
  displayNames,
  selectionAfterAdd,
  statusLabel,
  type BatchItem,
} from "./batch";

const item = (over: Partial<BatchItem> = {}): BatchItem => ({
  id: "a", name: "report.pdf", size: 1, status: "waiting", warnings: [], ...over,
});

describe("statusLabel", () => {
  it("labels each state, and a success with warnings is never a clean Done", () => {
    expect(statusLabel(item({ status: "done", warnings: ["Stopped at page 40 of 212 (time budget)."] })))
      .toBe("Done, with 1 warning");
    expect(statusLabel(item({ status: "rate_limited", waitSeconds: 7 }))).toBe("Waiting 7 s");
    expect(statusLabel(item({ status: "failed", error: "This PDF is password-protected." })))
      .toBe("This PDF is password-protected.");
  });

  it("covers the rest", () => {
    expect(statusLabel(item())).toBe("Waiting");
    expect(statusLabel(item({ status: "converting" }))).toBe("Converting…");
    expect(statusLabel(item({ status: "done" }))).toBe("Done");
    expect(statusLabel(item({ status: "done", warnings: ["a", "b"] }))).toBe("Done, with 2 warnings");
    expect(statusLabel(item({ status: "failed" }))).toBe("Conversion failed.");
  });
});

describe("announcements", () => {
  it("says each file's change once, with its name, and skips the quiet start", () => {
    const seen = new Map<string, string>();
    expect(announcements(seen, [item()])).toEqual([]);
    expect(announcements(seen, [item({ status: "converting" })])).toEqual(["report.pdf: Converting…"]);
    // A re-render with nothing new says nothing.
    expect(announcements(seen, [item({ status: "converting" })])).toEqual([]);
    expect(announcements(seen, [item({ status: "done", warnings: ["w"] })])).toEqual([
      "report.pdf: Done, with 1 warning",
    ]);
  });

  it("says a failure is a failure, whatever the engine's message", () => {
    const seen = new Map<string, string>();
    const big = "This demo accepts files up to 25 MB. Papyrus itself handles 50 MB — run it locally for anything larger.";
    expect(announcements(seen, [item({ status: "failed", error: big })])).toEqual([`report.pdf failed: ${big}`]);
  });

  it("tells two files of the same name apart", () => {
    const seen = new Map<string, string>();
    const twins = [item({ id: "a", status: "converting" }), item({ id: "b", status: "failed", error: "Bad." })];
    expect(announcements(seen, twins)).toEqual(["report.pdf: Converting…", "report.pdf (2) failed: Bad."]);
  });
});

describe("displayNames", () => {
  it("leaves a name used once alone and numbers the repeats in list order", () => {
    const names = displayNames([
      item({ id: "a" }),
      item({ id: "b", name: "notes.md" }),
      item({ id: "c" }),
      item({ id: "d" }),
    ]);
    expect([...names.values()]).toEqual(["report.pdf", "notes.md", "report.pdf (2)", "report.pdf (3)"]);
  });
});

describe("batchSummary", () => {
  it("ends a run with the whole batch's outcome", () => {
    const items = [
      item({ id: "a", status: "done" }),
      item({ id: "b", status: "done", warnings: ["w"] }),
      item({ id: "c", status: "failed", error: "Bad." }),
    ];
    expect(batchSummary(items)).toBe("Batch finished: 2 converted, 1 failed.");
  });

  it("leaves out a zero failure count and names what a Stop left behind", () => {
    expect(batchSummary([item({ id: "a", status: "done" }), item({ id: "b", status: "done" })])).toBe(
      "Batch finished: 2 converted.",
    );
    expect(batchSummary([item({ id: "a", status: "done" }), item({ id: "b" }), item({ id: "c" })])).toBe(
      "Batch stopped: 1 converted, 2 not converted yet.",
    );
  });

  it("says nothing for a single file, whose own line already said it", () => {
    expect(batchSummary([item({ status: "done" })])).toBeNull();
    expect(batchSummary([])).toBeNull();
  });
});

describe("the batch list", () => {
  const render = (items: BatchItem[]) =>
    renderToStaticMarkup(
      createElement(BatchList, { items, selectedId: null, onSelect: () => undefined, onDownload: () => undefined }),
    );
  const result = { markdown: "# A", filename: "report.pdf" } as BatchItem["result"];

  it("keeps a long name whole on hover while the row cuts it short", () => {
    const name = "Q3 board meeting minutes — final revised version for circulation to all directors (v7).docx";
    expect(render([item({ name })])).toContain(`title="${name}"`);
  });

  it("numbers a repeated name in the row and in its download button", () => {
    const html = render([item({ id: "a", status: "done", result }), item({ id: "b", status: "done", result })]);
    expect(html).toContain('title="report.pdf (2)"');
    expect(html).toContain('aria-label=".md — download report.pdf (2) as Markdown"');
    expect(html).toContain('aria-label=".md — download report.pdf as Markdown"');
  });

  it("tells a screen reader a failed row failed, without changing what it shows", () => {
    const html = render([item({ status: "failed", error: "This PDF is password-protected." })]);
    expect(html).toContain('<span class="sr-only">Failed: </span>This PDF is password-protected.');
    expect(html).not.toContain("download report.pdf");
  });
});

describe("abortableSleep", () => {
  it("waits the time it is given", async () => {
    const start = Date.now();
    await abortableSleep(30);
    expect(Date.now() - start).toBeGreaterThanOrEqual(25);
  });

  it("ends early when the signal fires, so Stop never waits out a 60 s rate limit", async () => {
    const controller = new AbortController();
    const start = Date.now();
    const done = abortableSleep(60_000, controller.signal);
    setTimeout(() => controller.abort(), 10);
    await done;
    expect(Date.now() - start).toBeLessThan(1000);
  });

  it("returns at once on a signal that already fired", async () => {
    const controller = new AbortController();
    controller.abort();
    const start = Date.now();
    await abortableSleep(60_000, controller.signal);
    expect(Date.now() - start).toBeLessThan(100);
  });
});

describe("selectionAfterAdd", () => {
  it("a fresh batch, or one added after the last one finished, shows its first new file", () => {
    expect(selectionAfterAdd(null, "new", false)).toBe("new");
    expect(selectionAfterAdd("old", "new", false)).toBe("new");
  });
  it("files added mid-batch leave the visitor's choice alone", () => {
    expect(selectionAfterAdd("old", "new", true)).toBe("old");
    expect(selectionAfterAdd(null, "new", true)).toBe("new");
  });
});
