import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { DOCS_DIR, EXCLUDED, listContentFiles, titleOf } from "@/lib/content";
import { createDocsSource } from "@/lib/tree";
import { renderLlmsIndex } from "@/lib/llms";
import { resolveDocHref } from "@/lib/links";
import { CAPTURE_PATH, captureBody, pageAddress, posthogHost, viewedPage } from "@/lib/analytics";

/** What the docs folder holds, worked out here independently of lib/content. */
function expectedFiles(): string[] {
  const top = readdirSync(DOCS_DIR).filter((f) => f.endsWith(".md"));
  const nested = ["guides", "dev"].flatMap((folder) =>
    readdirSync(path.join(DOCS_DIR, folder))
      .filter((f) => f.endsWith(".md"))
      .map((f) => `${folder}/${f}`),
  );
  return [...top, ...nested].filter((f) => !["privacy-evidence.md", "MCP-LISTINGS.md"].includes(f)).sort();
}

/** The loader as the app builds it, with each page's title read from its H1. */
function testSource() {
  return createDocsSource(
    listContentFiles().map((file) => ({
      type: "page" as const,
      path: file,
      data: { title: titleOf(readFileSync(path.join(DOCS_DIR, file), "utf8")) },
    })),
  );
}

describe("content", () => {
  it("lists every docs page except the exclusions", () => {
    expect(listContentFiles()).toEqual(expectedFiles());
  });

  it("never includes the superpowers ledgers or the excluded pages", () => {
    const files = listContentFiles();
    expect(files.some((f) => f.startsWith("superpowers/"))).toBe(false);
    for (const excluded of EXCLUDED) expect(files).not.toContain(excluded);
  });

  it("reads the title from the first H1", () => {
    expect(titleOf("# The Papyrus Document IR\n\nEvery parser...")).toBe("The Papyrus Document IR");
    expect(titleOf("intro\n\n# Later\n")).toBe("Later");
  });
});

describe("source", () => {
  const source = testSource();

  it("has a page for every docs page, at a lowercase slug", () => {
    const urls = source.getPages().map((p) => p.url).sort();
    const expected = expectedFiles()
      .map((f) => `/${f.replace(/\.md$/, "").toLowerCase()}`)
      .sort();
    expect(urls).toEqual(expected);
  });

  it("no page slug comes from docs/superpowers", () => {
    for (const page of source.getPages()) expect(page.slugs[0]).not.toBe("superpowers");
  });

  /** Section name → the URLs of its sidebar links, in order. */
  function sections(): Record<string, string[]> {
    const out: Record<string, string[]> = {};
    let current = "";
    for (const node of source.getPageTree().children) {
      if (node.type === "separator") current = String(node.name);
      else if (node.type === "page") (out[current] ??= []).push(node.url);
      else (out[current] ??= []).push(`folder:${String(node.name)}`);
    }
    return out;
  }

  it("orders Get started as the IA says, with the new pages", () => {
    expect(sections()["Get started"]).toEqual(["/in-plain-english", "/quickstart", "/installation", "/interfaces"]);
  });

  it("puts the guides, Docker, Cloud and Dev under Use Papyrus", () => {
    expect(sections()["Use Papyrus"]).toEqual([
      "/guides/mcp-claude-code",
      "/guides/rag-langchain",
      "/guides/rag-llamaindex",
      "/integrations",
      "/guides/ci",
      "/docker",
      "/cloud",
      "/dev",
    ]);
  });

  it("lists the Papyrus Dev API reference, keys and limits under Papyrus Dev API", () => {
    // docs/dev.md and the docs/dev/ folder share a name; meta.json names the
    // page as "dev.md" so it is not taken for the folder.
    expect(sections()["Papyrus Dev API"]).toEqual(["/dev/api-reference", "/dev/keys", "/dev/limits"]);
  });

  it("puts configuration, errors, troubleshooting and the two links under More", () => {
    expect(sections()["More"]).toEqual([
      "/configuration",
      "/errors",
      "/troubleshooting",
      "/ir.schema.json",
      "https://github.com/abhichat85/papyrus/blob/main/CHANGELOG.md",
    ]);
  });

  it("puts every page in the sidebar exactly once, in the spec's sections", () => {
    const tree = source.getPageTree();
    const urls: string[] = [];
    const separators: string[] = [];
    const walk = (nodes: typeof tree.children) => {
      for (const node of nodes) {
        if (node.type === "page" && !node.external) urls.push(node.url);
        if (node.type === "separator") separators.push(String(node.name));
        if (node.type === "folder") walk(node.children);
      }
    };
    walk(tree.children);
    const pages = source.getPages().map((p) => p.url);
    for (const url of pages) expect(urls.filter((u) => u === url)).toHaveLength(1);
    expect(separators).toEqual(["Get started", "Use Papyrus", "How it works", "Interfaces", "Papyrus Dev API", "More"]);
  });
});

describe("llms.txt", () => {
  it("contains every page title and URL", async () => {
    const source = testSource();
    const text = await renderLlmsIndex(source, "https://docs.example.test");
    for (const page of source.getPages()) {
      expect(text).toContain(page.data.title!);
      expect(text).toContain(`https://docs.example.test${page.url}`);
    }
  });

  it("opens with one title and leaves external links as they are", async () => {
    const text = await renderLlmsIndex(testSource(), "https://docs.example.test");
    expect(text.startsWith("# Papyrus docs\n\n> ")).toBe(true);
    expect(text.match(/^# /gm)).toHaveLength(1);
    expect(text).toContain("(https://github.com/abhichat85/papyrus/blob/main/CHANGELOG.md)");
  });
});

describe("links", () => {
  it("sends a link between included pages to the page's route", () => {
    expect(resolveDocHref("quickstart.md", "IR.md")).toBe("/ir");
    expect(resolveDocHref("guides/ci.md", "../http-api.md")).toBe("/http-api");
    expect(resolveDocHref("integrations.md", "guides/rag-langchain.md")).toBe("/guides/rag-langchain");
    expect(resolveDocHref("python.md", "errors.md#codes")).toBe("/errors#codes");
    expect(resolveDocHref("dev/limits.md", "keys.md")).toBe("/dev/keys");
    expect(resolveDocHref("dev/api-reference.md", "../errors.md")).toBe("/errors");
    expect(resolveDocHref("dev.md", "dev/keys.md")).toBe("/dev/keys");
  });

  it("serves the IR schema from the docs site", () => {
    expect(resolveDocHref("IR.md", "ir.schema.json")).toBe("/ir.schema.json");
  });

  it("sends excluded pages and repo files to GitHub", () => {
    const gh = "https://github.com/abhichat85/papyrus/blob/main";
    expect(resolveDocHref("ARCHITECTURE.md", "../AGENTS.md")).toBe(`${gh}/AGENTS.md`);
    expect(resolveDocHref("security.md", "privacy-evidence.md")).toBe(`${gh}/docs/privacy-evidence.md`);
    expect(resolveDocHref("guides/ci.md", "../../README.md#install")).toBe(`${gh}/README.md#install`);
  });

  it("leaves absolute URLs, mail links and in-page anchors alone", () => {
    for (const href of ["https://example.com/a.md", "mailto:a@b.c", "#limits", "/formats"]) {
      expect(resolveDocHref("cli.md", href)).toBe(href);
    }
  });
});

describe("analytics", () => {
  const source = testSource();

  it("reports a known page's slug", () => {
    expect(viewedPage(source, ["guides", "ci"])).toBe("guides/ci");
    expect(viewedPage(source, ["ir"])).toBe("ir");
  });

  it("reports nothing for a path that is not a page, so a pasted URL never reaches analytics", () => {
    expect(viewedPage(source, ["https:", "x.com", "file.pdf"])).toBeNull();
    expect(viewedPage(source, ["superpowers", "plan"])).toBeNull();
    expect(viewedPage(source, undefined)).toBeNull();
  });

  it("sends page views only for known pages, without query or fragment", () => {
    const known = new Set(["/quickstart", "/guides/ci"]);
    expect(pageAddress("https://d.test/guides/ci?q=secret#x", known)).toBe("https://d.test/guides/ci");
    expect(pageAddress("https://d.test/https:/x.com/file.pdf", known)).toBeNull();
    expect(pageAddress("https://d.test/nope", known)).toBeNull();
    expect(pageAddress("::", known)).toBeNull();
  });

  it("builds an anonymous PostHog event with the page path and nothing else", () => {
    expect(captureBody("k", "docs_viewed", "id", { page: "guides/ci" }, "https://d.test/guides/ci")).toEqual({
      api_key: "k",
      event: "docs_viewed",
      distinct_id: "id",
      properties: {
        page: "guides/ci",
        $current_url: "https://d.test/guides/ci",
        $pathname: "/guides/ci",
        $process_person_profile: false,
        $geoip_disable: true,
      },
    });
  });

  it("sends through the same-origin capture path, PostHog Cloud US by default", () => {
    expect(CAPTURE_PATH).toBe("/ingest/i/v0/e");
    expect(posthogHost(undefined)).toBe("https://us.i.posthog.com");
    expect(posthogHost("https://eu.i.posthog.com/")).toBe("https://eu.i.posthog.com");
    expect(posthogHost("http://evil.test")).toBe("https://us.i.posthog.com");
  });
});
