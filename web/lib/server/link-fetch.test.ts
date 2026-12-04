import http from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { LinkError, documentKind, fetchPublicDocument, isPublicAddress, linkFromPath } from "./link-fetch";

describe("isPublicAddress", () => {
  it.each([
    "127.0.0.1",
    "10.1.2.3",
    "172.16.0.1",
    "172.31.255.255",
    "192.168.1.1",
    "169.254.169.254",
    "100.64.0.1",
    "0.0.0.0",
    "224.0.0.1",
    "255.255.255.255",
    "::1",
    "::",
    "fe80::1",
    "fd00::1",
    "::ffff:127.0.0.1",
    "::ffff:10.0.0.1",
    "64:ff9b::a9fe:a9fe",
    "not an ip",
  ])("refuses %s", (ip) => {
    expect(isPublicAddress(ip)).toBe(false);
  });

  it.each(["8.8.8.8", "1.1.1.1", "172.32.0.1", "2606:4700:4700::1111", "::ffff:8.8.8.8"])("allows %s", (ip) => {
    expect(isPublicAddress(ip)).toBe(true);
  });
});

describe("linkFromPath", () => {
  it("reads a link whose double slash the router collapsed", () => {
    expect(linkFromPath(["https:", "arxiv.org", "pdf", "1706.03762"], {})?.toString()).toBe("https://arxiv.org/pdf/1706.03762");
  });

  it("adds https to a bare host and keeps the link's own query, not ours", () => {
    expect(linkFromPath(["example.com", "a.pdf"], { download: "1", format: "md" })?.toString()).toBe(
      "https://example.com/a.pdf?download=1",
    );
  });

  it("leaves the site's own paths alone", () => {
    expect(linkFromPath(["favicon.ico"], {})).toBeNull();
    expect(linkFromPath(["about"], {})).toBeNull();
    expect(linkFromPath(["https:"], {})).toBeNull();
  });
});

describe("documentKind", () => {
  it("maps document types and trusts the extension for generic types", () => {
    expect(documentKind("application/pdf", "/x")).toBe("pdf");
    expect(documentKind("application/octet-stream", "/report.docx")).toBe("docx");
    expect(documentKind("text/plain; charset=utf-8", "/notes")).toBe("txt");
    expect(documentKind("image/png", "/photo.png")).toBeNull();
    expect(documentKind("application/octet-stream", "/setup.exe")).toBeNull();
  });
});

describe("fetchPublicDocument refuses non-public targets", () => {
  const opts = { maxBytes: 1024 * 1024, timeoutMs: 3000 };

  it.each([
    ["http://127.0.0.1/doc.pdf", "blocked"],
    ["http://localhost/doc.pdf", "blocked"],
    ["http://[::1]/doc.pdf", "blocked"],
    ["http://169.254.169.254/latest/meta-data/", "blocked"],
    ["http://[::ffff:10.0.0.1]/doc.pdf", "blocked"],
    ["http://example.com:8080/doc.pdf", "blocked"],
    ["http://user:pass@example.com/doc.pdf", "blocked"],
    ["ftp://example.com/doc.pdf", "bad_link"],
    ["file:///etc/passwd", "bad_link"],
  ])("%s", async (link, code) => {
    await expect(fetchPublicDocument(new URL(link), opts)).rejects.toMatchObject({ code });
  });
});

describe("fetchPublicDocument against a stand-in server", () => {
  let server: http.Server;
  let base: string;

  beforeAll(async () => {
    server = http.createServer((request, response) => {
      const path = request.url ?? "/";
      if (path === "/doc.pdf") {
        response.writeHead(200, { "content-type": "application/pdf" });
        return response.end("%PDF-1.4 fake");
      }
      if (path === "/hop") {
        response.writeHead(302, { location: "/doc.pdf" });
        return response.end();
      }
      if (path === "/loop") {
        response.writeHead(302, { location: "/loop" });
        return response.end();
      }
      if (path === "/big.pdf") {
        response.writeHead(200, { "content-type": "application/pdf" });
        return response.end(Buffer.alloc(2048));
      }
      if (path === "/slow.pdf") {
        response.writeHead(200, { "content-type": "application/pdf" });
        response.write("%PDF");
        return; // never ends
      }
      if (path === "/to-metadata") {
        response.writeHead(302, { location: "http://169.254.169.254/latest/meta-data/" });
        return response.end();
      }
      if (path === "/to-private") {
        response.writeHead(301, { location: "http://10.0.0.1/doc.pdf" });
        return response.end();
      }
      if (path === "/to-file") {
        response.writeHead(302, { location: "file:///etc/passwd" });
        return response.end();
      }
      if (path === "/image.png") {
        response.writeHead(200, { "content-type": "image/png" });
        return response.end("png");
      }
      if (path === "/attached") {
        response.writeHead(200, {
          "content-type": "application/octet-stream",
          "content-disposition": 'attachment; filename="Q3 deck.pptx"',
        });
        return response.end("PK fake");
      }
      response.writeHead(404);
      response.end();
    });
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  });

  afterAll(() => new Promise<void>((resolve) => server.close(() => resolve())));

  const local = { maxBytes: 1024, timeoutMs: 1500, allowLoopbackForTests: true };

  it("fetches a document and names it", async () => {
    const got = await fetchPublicDocument(new URL(`${base}/doc.pdf`), local);
    expect(got.kind).toBe("pdf");
    expect(got.filename).toBe("doc.pdf");
    expect(new TextDecoder().decode(got.bytes)).toBe("%PDF-1.4 fake");
  });

  it("follows a redirect, and stops a redirect loop", async () => {
    expect((await fetchPublicDocument(new URL(`${base}/hop`), local)).url.pathname).toBe("/doc.pdf");
    await expect(fetchPublicDocument(new URL(`${base}/loop`), local)).rejects.toMatchObject({ code: "too_many_redirects" });
  });

  it("checks every redirect, so a public link cannot bounce into private space", async () => {
    await expect(fetchPublicDocument(new URL(`${base}/to-metadata`), local)).rejects.toMatchObject({ code: "blocked" });
    await expect(fetchPublicDocument(new URL(`${base}/to-private`), local)).rejects.toMatchObject({ code: "blocked" });
    await expect(fetchPublicDocument(new URL(`${base}/to-file`), local)).rejects.toMatchObject({ code: "bad_link" });
  });

  it("stops at the size cap and the time limit", async () => {
    await expect(fetchPublicDocument(new URL(`${base}/big.pdf`), local)).rejects.toMatchObject({ code: "too_large" });
    await expect(fetchPublicDocument(new URL(`${base}/slow.pdf`), local)).rejects.toMatchObject({ code: "timeout" });
  });

  it("refuses types it does not convert, and reads the filename header", async () => {
    await expect(fetchPublicDocument(new URL(`${base}/image.png`), local)).rejects.toBeInstanceOf(LinkError);
    expect((await fetchPublicDocument(new URL(`${base}/attached`), local)).filename).toBe("Q3 deck.pptx");
  });

  it("without the test switch, the same local server is refused", async () => {
    await expect(fetchPublicDocument(new URL(`${base}/doc.pdf`), { maxBytes: 1024 })).rejects.toMatchObject({ code: "blocked" });
  });
});
