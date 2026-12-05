import { describe, expect, it } from "vitest";
import { abortableSleep, announcements, selectionAfterAdd, statusLabel, type BatchItem } from "./batch";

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
