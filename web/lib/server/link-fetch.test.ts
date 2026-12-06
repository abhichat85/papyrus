import http from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { LinkError, USER_AGENT, documentKind, fetchPublicDocument, isOwnFetcher, isOwnHost, isPublicAddress, linkFromPath, ownHosts } from "./link-fetch";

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

  it.each([
    ["wp-login.php"],
    ["xmlrpc.php"],
    ["config.yml"],
    ["backup.sql"],
    ["next.config.ts"],
    [".env"],
    ["web.config"],
    ["sitemap_index.xml"],
    ["README.md"],
    ["backup.zip"],
    ["install.sh"],
    ["wp-admin", "setup-config.php"],
    ["admin.php", "x"],
  ])("does not treat the scanner path /%s as a link", (...segments) => {
    expect(linkFromPath(segments, {})).toBeNull();
  });

  it.each([
    [["example.com", "page"], "https://example.com/page"],
    [["example.com"], "https://example.com/"],
    [["en.wikipedia.org", "wiki", "X"], "https://en.wikipedia.org/wiki/X"],
    [["arxiv.org", "pdf", "1706.03762"], "https://arxiv.org/pdf/1706.03762"],
    [["bun.sh", "docs"], "https://bun.sh/docs"],
    [["docs.python.org", "3", "tutorial", "index.html"], "https://docs.python.org/3/tutorial/index.html"],
    [["example.ai", "report.pdf"], "https://example.ai/report.pdf"],
    [["https:", "github.com", "a", "b", "blob", "main", "README.md"], "https://github.com/a/b/blob/main/README.md"],
    [["https:", "example.com", "backup.zip"], "https://example.com/backup.zip"],
  ])("still reads the real link %j", (segments, link) => {
    expect(linkFromPath(segments, {})?.toString()).toBe(link);
  });

  it("an explicit scheme is always a link, even for a host that looks like a file", () => {
    expect(linkFromPath(["https:", "install.sh"], {})?.toString()).toBe("https://install.sh/");
  });

  it("does not throw on a malformed escape", () => {
    expect(linkFromPath(["%E0%A4%A"], {})).toBeNull();
  });
});

describe("the site's own hosts", () => {
  it("come from the environment, plus the default deployments", () => {
    const hosts = ownHosts({
      SITE_URL: "https://papyrus.example.ai/",
      NEXT_PUBLIC_DOCS_URL: "https://docs.papyrus.example.ai",
      PAPYRUS_API_URL: "https://papyrus-api-abc123-uc.a.run.app",
    });
    expect(hosts).toEqual(
      expect.arrayContaining(["papyrus.example.ai", "docs.papyrus.example.ai", "papyrus-api-abc123-uc.a.run.app", "papyrus-web.vercel.app", "papyrus-docs.vercel.app"]),
    );
    expect(ownHosts({ SITE_URL: "not a url" })).toEqual(["papyrus-web.vercel.app", "papyrus-docs.vercel.app"]);
  });

  it("are refused, with their subdomains and the project's preview deployments", () => {
    const hosts = ownHosts({ SITE_URL: "https://papyrus.example.ai" });
    for (const host of ["papyrus.example.ai", "api.papyrus.example.ai", "PAPYRUS-WEB.vercel.app", "papyrus-web-git-x-team.vercel.app", "papyrus-engine-123.us-central1.run.app"]) {
      expect(isOwnHost(host, hosts), host).toBe(true);
    }
    for (const host of ["example.ai", "notpapyrus.example.ai.evil.com", "other.vercel.app", "papyrus.vercel.app.evil.com"]) {
      expect(isOwnHost(host, hosts), host).toBe(false);
    }
  });

  it("are never fetched", async () => {
    for (const link of ["https://papyrus-web.vercel.app/https://example.com/a.pdf", "https://papyrus-docs.vercel.app/", "https://papyrus.example.ai/x.pdf"]) {
      await expect(
        fetchPublicDocument(new URL(link), { maxBytes: 1024, timeoutMs: 1000, ownHosts: ["papyrus.example.ai"] }),
      ).rejects.toMatchObject({ code: "blocked" });
    }
  });

  it("recognise the fetcher's own User-Agent", () => {
    expect(isOwnFetcher(USER_AGENT)).toBe(true);
    expect(isOwnFetcher("Mozilla/5.0")).toBe(false);
    expect(isOwnFetcher(null)).toBe(false);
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
      if (path === "/trickle.pdf") {
        // A byte every 150 ms: never idle long enough for the idle timeout.
        response.writeHead(200, { "content-type": "application/pdf" });
        const timer = setInterval(() => response.write("x"), 150);
        response.on("close", () => clearInterval(timer));
        return;
      }
      if (path === "/forever.png") {
        // The wrong type with a body that never ends: refused from the headers alone.
        response.writeHead(200, { "content-type": "image/png" });
        response.write(Buffer.alloc(512));
        return;
      }
      if (path === "/declared-big.pdf") {
        response.writeHead(200, { "content-type": "application/pdf", "content-length": String(10 * 1024 * 1024) });
        response.write("%PDF");
        return;
      }
      if (path === "/gone") {
        response.writeHead(410);
        return response.end();
      }
      if (path === "/ua") {
        response.writeHead(200, { "content-type": "text/plain" });
        return response.end(request.headers["user-agent"]);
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

  const local = { maxBytes: 1024, timeoutMs: 1500, allowLoopbackForTests: true, ownHosts: [] };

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

  it("holds one deadline across the whole fetch, not just an idle timeout", async () => {
    const started = Date.now();
    await expect(
      fetchPublicDocument(new URL(`${base}/trickle.pdf`), { ...local, maxBytes: 1024 * 1024, timeoutMs: 1000 }),
    ).rejects.toMatchObject({ code: "timeout" });
    expect(Date.now() - started).toBeLessThan(2500);
  });

  it("refuses the wrong type and an oversized declared length before reading the body", async () => {
    const started = Date.now();
    await expect(fetchPublicDocument(new URL(`${base}/forever.png`), local)).rejects.toMatchObject({ code: "unsupported" });
    await expect(fetchPublicDocument(new URL(`${base}/declared-big.pdf`), local)).rejects.toMatchObject({ code: "too_large" });
    expect(Date.now() - started).toBeLessThan(1000);
  });

  it("says not_found for a 404 or 410, so the routes can answer 404", async () => {
    await expect(fetchPublicDocument(new URL(`${base}/missing.pdf`), local)).rejects.toMatchObject({ code: "not_found", message: "Nothing was found at that link (404)." });
    await expect(fetchPublicDocument(new URL(`${base}/gone`), local)).rejects.toMatchObject({ code: "not_found" });
  });

  it("identifies itself with its own User-Agent", async () => {
    const got = await fetchPublicDocument(new URL(`${base}/ua`), local);
    expect(new TextDecoder().decode(got.bytes)).toBe(USER_AGENT);
  });

  it("without the test switch, the same local server is refused", async () => {
    await expect(fetchPublicDocument(new URL(`${base}/doc.pdf`), { maxBytes: 1024 })).rejects.toMatchObject({ code: "blocked" });
  });
});

describe("an unknown host", () => {
  it("is 'That site could not be found.'", async () => {
    await expect(
      fetchPublicDocument(new URL("https://no-such-host-papyrus-test.invalid/a.pdf"), { maxBytes: 1024, timeoutMs: 5000 }),
    ).rejects.toMatchObject({ code: "not_found", message: "That site could not be found." });
  });
});
