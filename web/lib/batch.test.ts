import { describe, expect, it, vi } from "vitest";
import { CAP_MESSAGE, SLOW_AFTER_MS, WARMING_MESSAGE, addFiles, statusLabel, retryDelay, runQueue, uploadLimitFrom, MAX_BATCH, type BatchItem } from "./batch";

const item = (id: string, over: Partial<BatchItem> = {}): BatchItem => ({
  id, name: id, size: 1, status: "waiting", warnings: [], ...over,
});
const ok = (body: object = { markdown: "# hi", warnings: [] }) =>
  new Response(JSON.stringify(body), { status: 200 });
const fail = (status: number, body: object, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers });

describe("runQueue", () => {
  it("converts one at a time, in order", async () => {
    let inFlight = 0, maxInFlight = 0;
    const order: string[] = [];
    const final = await runQueue([item("a"), item("b"), item("c")], {
      convert: async (id) => {
        inFlight++; maxInFlight = Math.max(maxInFlight, inFlight);
        order.push(id);
        await new Promise((r) => setTimeout(r, 5));
        inFlight--;
        return ok();
      },
      sleep: async () => {},
      onChange: () => {},
    });
    expect(maxInFlight).toBe(1);
    expect(order).toEqual(["a", "b", "c"]);
    expect(final.map((i) => i.status)).toEqual(["done", "done", "done"]);
  });

  it("waits out a 429 and retries the same file without failing it", async () => {
    const sleeps: number[] = [];
    const statuses: string[] = [];
    let calls = 0;
    const final = await runQueue([item("a")], {
      convert: async () => (++calls === 1 ? fail(429, { error: "slow down" }, { "retry-after": "7" }) : ok()),
      sleep: async (ms) => { sleeps.push(ms); },
      onChange: (items) => statuses.push(`${items[0].status}:${items[0].waitSeconds ?? ""}`),
    });
    expect(sleeps).toEqual([7000]);
    expect(calls).toBe(2);
    expect(statuses).toContain("rate_limited:7");
    expect(final[0].status).toBe("done");
    expect(final[0].waitSeconds).toBeUndefined();
  });

  it.each([502, 503, 504])("tries a file once more after a %i, then converts it", async (status) => {
    let calls = 0;
    const final = await runQueue([item("a")], {
      convert: async () => (++calls === 1 ? fail(status, { error: "cold", code: "engine_starting" }) : ok()),
      sleep: async () => {},
      onChange: () => {},
    });
    expect(calls).toBe(2);
    expect(final[0].status).toBe("done");
    expect(final[0].slow).toBeUndefined();
  });

  it("tries only once more, then shows the normal error", async () => {
    let calls = 0;
    const final = await runQueue([item("a")], {
      convert: async () => (++calls, fail(504, { error: "The converter is starting up — try again in a moment.", code: "engine_starting" })),
      sleep: async () => {},
      onChange: () => {},
    });
    expect(calls).toBe(2);
    expect(final[0]).toMatchObject({ status: "failed", code: "engine_starting" });
    expect(final[0].slow).toBeUndefined();
  });

  it("says the converter is starting once a conversion passes 8 s, and stops saying it when done", async () => {
    vi.useFakeTimers();
    try {
      const labels: string[] = [];
      const run = runQueue([item("a")], {
        convert: () => new Promise((resolve) => setTimeout(() => resolve(ok()), 20_000)),
        sleep: async () => {},
        onChange: (items) => labels.push(statusLabel(items[0])),
      });
      await vi.advanceTimersByTimeAsync(SLOW_AFTER_MS - 1);
      expect(labels).not.toContain(WARMING_MESSAGE);
      await vi.advanceTimersByTimeAsync(2);
      expect(labels.at(-1)).toBe(WARMING_MESSAGE);
      await vi.advanceTimersByTimeAsync(20_000);
      const final = await run;
      expect(final[0].status).toBe("done");
      expect(final[0].slow).toBeUndefined();
    } finally {
      vi.useRealTimers();
    }
  });

  it.each([[null, 5], ["soon", 5], ["3600", 60], ["2", 2], ["0", 1], ["-3", 5], ["", 5]])(
    "retryDelay(%s) = %i",
    (h, s) => { expect(retryDelay(h)).toBe(s); },
  );

  it("one failure never stops the rest", async () => {
    const final = await runQueue([item("a"), item("b"), item("c")], {
      convert: async (id) => {
        if (id === "b") return fail(422, { error: "This PDF is password-protected.", request_id: "req-9" });
        if (id === "c") throw new TypeError("fetch failed");
        return ok();
      },
      sleep: async () => {},
      onChange: () => {},
    });
    expect(final.map((i) => i.status)).toEqual(["done", "failed", "failed"]);
    expect(final[1].error).toBe("This PDF is password-protected.");
    expect(final[1].requestId).toBe("req-9");
    expect(final[2].error).toBe("Network error — check your connection and try again.");
  });

  it("never fails a file for a rate limit, however many 429s", async () => {
    const sleeps: number[] = [];
    let calls = 0;
    const final = await runQueue([item("a")], {
      convert: async () => (++calls <= 8 ? fail(429, { error: "slow" }, { "retry-after": "0" }) : ok()),
      sleep: async (ms) => { sleeps.push(ms); },
      onChange: () => {},
    });
    expect(final[0].status).toBe("done");
    expect(sleeps).toHaveLength(8);
    expect(sleeps.every((ms) => ms >= 1000)).toBe(true);
  });

  it("keeps the engine's error code on a failed file, and \"network\" for a dropped connection", async () => {
    const final = await runQueue([item("a"), item("b"), item("c")], {
      convert: async (id) => {
        if (id === "a") return fail(422, { error: "Encrypted.", code: "encrypted" });
        if (id === "b") return fail(500, {});
        throw new TypeError("fetch failed");
      },
      sleep: async () => {},
      onChange: () => {},
    });
    expect(final.map((i) => i.code)).toEqual(["encrypted", "error", "network"]);
  });

  it("fails a 200 whose body has no markdown", async () => {
    const final = await runQueue([item("a")], {
      convert: async () => ok({ warnings: [] }),
      sleep: async () => {},
      onChange: () => {},
    });
    expect(final[0].status).toBe("failed");
    expect(final[0].error).toBe("Conversion failed.");
  });

  it("falls back to a generic message only when there is no body", async () => {
    const final = await runQueue([item("a")], {
      convert: async () => new Response("", { status: 500 }),
      sleep: async () => {},
      onChange: () => {},
    });
    expect(final[0].error).toBe("Conversion failed.");
  });

  it("takes warnings from the body and keeps the result", async () => {
    const final = await runQueue([item("a")], {
      convert: async () => ok({ markdown: "x", warnings: ["scanned page"] }),
      sleep: async () => {},
      onChange: () => {},
    });
    expect(final[0].warnings).toEqual(["scanned page"]);
    expect(final[0].result?.markdown).toBe("x");
  });

  it("picks up files added while running", async () => {
    const items = [item("a")];
    const order: string[] = [];
    const final = await runQueue(items, {
      convert: async (id) => {
        order.push(id);
        if (id === "a") items.push(item("late"));
        return ok();
      },
      sleep: async () => {},
      onChange: () => {},
    });
    expect(order).toEqual(["a", "late"]);
    expect(final.find((i) => i.id === "late")?.status).toBe("done");
  });

  it("stops after the current file when cancelled", async () => {
    const controller = new AbortController();
    const order: string[] = [];
    const final = await runQueue([item("a"), item("b"), item("c")], {
      convert: async (id) => { order.push(id); controller.abort(); return ok(); },
      sleep: async () => {},
      onChange: () => {},
      signal: controller.signal,
    });
    expect(order).toEqual(["a"]);
    expect(final.map((i) => i.status)).toEqual(["done", "waiting", "waiting"]);
  });

  it("returns a rate-limited file to waiting when cancelled during the wait", async () => {
    const controller = new AbortController();
    const final = await runQueue([item("a"), item("b")], {
      convert: async () => fail(429, { error: "slow" }, { "retry-after": "3" }),
      sleep: async () => { controller.abort(); },
      onChange: () => {},
      signal: controller.signal,
    });
    expect(final.map((i) => i.status)).toEqual(["waiting", "waiting"]);
  });

  it("survives a network drop mid-batch and carries on", async () => {
    let n = 0;
    const final = await runQueue([item("a"), item("b"), item("c")], {
      convert: async () => { n++; if (n === 2) throw new Error("offline"); return ok(); },
      sleep: async () => {},
      onChange: () => {},
    });
    expect(final.map((i) => i.status)).toEqual(["done", "failed", "done"]);
  });
});

describe("addFiles", () => {
  const nineteen = Array.from({ length: 19 }, (_, i) => item(`f${i}`));

  it("refuses files past the 20 cap", () => {
    const { items, refused } = addFiles(nineteen, [{ name: "x", size: 1 }, { name: "y", size: 1 }], 4_000_000);
    expect(items).toHaveLength(MAX_BATCH);
    expect(refused).toEqual(["y"]);
    expect(CAP_MESSAGE).toBe("Up to 20 files at a time.");
    expect(items.at(-1)?.name).toBe("x");
  });

  it("flags oversized files as failed with the limit message", () => {
    const { items } = addFiles([], [{ name: "big.pdf", size: 5_000_000 }], 4 * 1024 * 1024);
    expect(items[0].status).toBe("failed");
    expect(items[0].error).toBe(
      "This demo accepts files up to 4 MB. Papyrus itself handles 50 MB — run it locally for anything larger.",
    );
  });

  it("falls back to the 4 MB ceiling when the server sends no usable limit", () => {
    expect(uploadLimitFrom(null)).toBe(4 * 1024 * 1024);
    expect(uploadLimitFrom({})).toBe(4 * 1024 * 1024);
    expect(uploadLimitFrom({ upload_limit_bytes: "big" })).toBe(4 * 1024 * 1024);
    expect(uploadLimitFrom({ upload_limit_bytes: 25 * 1024 * 1024 })).toBe(25 * 1024 * 1024);
    const { items } = addFiles([], [{ name: "big.pdf", size: 5_000_000 }], uploadLimitFrom(undefined));
    expect(items[0].status).toBe("failed");
  });

  it("gives every item a unique id and does not mutate the input", () => {
    const before: BatchItem[] = [];
    const { items } = addFiles(before, [{ name: "a", size: 1 }, { name: "a", size: 1 }], 100);
    expect(before).toHaveLength(0);
    expect(new Set(items.map((i) => i.id)).size).toBe(2);
  });
});
