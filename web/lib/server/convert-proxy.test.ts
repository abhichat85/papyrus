import { describe, expect, it } from "vitest";
import { engineForm, relayHeaders } from "./convert-proxy";

describe("engineForm", () => {
  it("asks the engine for everything the package needs, in one request", () => {
    const form = engineForm(new FormData(), new File(["x"], "a.txt"));
    expect(form.get("include")).toBe("chunks,compare,ir,manifest");
    expect(form.get("images")).toBe("placeholder");
    expect(form.get("chunk")).toBe("true");
    expect(form.get("chunk_size")).toBe("1200");
    expect(form.get("frontmatter")).toBe("true");
    expect((form.get("file") as File).name).toBe("a.txt");
  });

  it("passes through the visitor's chunk size and frontmatter choice", () => {
    const incoming = new FormData();
    incoming.append("chunk_size", "800");
    incoming.append("frontmatter", "false");
    const form = engineForm(incoming, new File(["x"], "a.txt"));
    expect(form.get("chunk_size")).toBe("800");
    expect(form.get("frontmatter")).toBe("false");
  });
});

describe("relayHeaders", () => {
  it("relays the rate-limit wait and the request id", () => {
    const h = relayHeaders(new Response("{}", { status: 429, headers: { "retry-after": "12", "x-request-id": "abc" } }));
    expect(h.get("retry-after")).toBe("12");
    expect(h.get("x-request-id")).toBe("abc");
  });

  it("relays the page count and omits headers the engine did not send", () => {
    const h = relayHeaders(new Response("{}", { headers: { "x-papyrus-pages": "7", "content-type": "application/json" } }));
    expect(h.get("x-papyrus-pages")).toBe("7");
    expect(h.has("retry-after")).toBe(false);
    expect(h.has("content-type")).toBe(false);
  });
});
