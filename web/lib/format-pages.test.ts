import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import formats from "../content/formats.json";
import examples from "../content/format-examples.json";
import { HOSTED_FILE_LABEL, HOSTED_PDF_PAGES } from "./limits";
import {
  FORMAT_PAGES,
  docsPage,
  exampleFor,
  exampleTitleFor,
  familyOf,
  findFormatPage,
  headingFor,
  hostedLimitForFamily,
  hostedLimitsFor,
  limitFamiliesFor,
  localLimitsOf,
  presetFor,
  runStepsFor,
} from "./format-pages";

/** The sample names make_samples.py writes: every `<name>.save(OUT / "file")`, as deploy_site.sh reads them. */
function writtenSamples(): string[] {
  const script = readFileSync(path.join(process.cwd(), "..", "scripts", "make_samples.py"), "utf8");
  return [...script.matchAll(/^\s*[A-Za-z_]*\.save\(OUT \/ "([^"]+)"\)/gm)].map((match) => match[1]);
}

describe("FORMAT_PAGES", () => {
  it("is exactly the ten format pages, in order", () => {
    expect(FORMAT_PAGES.map((page) => page.slug)).toEqual([
      "pdf",
      "word",
      "excel",
      "powerpoint",
      "html",
      "website",
      "csv",
      "json",
      "epub",
      "chatgpt-claude",
    ]);
  });

  it("has no image page (D2: OCR is local only)", () => {
    for (const page of FORMAT_PAGES) expect(page.slug).not.toMatch(/image/);
  });

  it("names a family that exists in formats.json for every page", () => {
    const families = new Set(formats.families.map((family) => family.family));
    for (const page of FORMAT_PAGES) expect(families, page.slug).toContain(page.family);
  });

  it("points every file-mode page's sample at a file make_samples.py writes", () => {
    const written = writtenSamples();
    expect(written.length).toBeGreaterThanOrEqual(8);
    for (const page of FORMAT_PAGES.filter((p) => p.mode === "file" && p.sample)) {
      expect(page.sample, page.slug).toMatch(/^\/samples\//);
      expect(written, page.slug).toContain(page.sample!.replace(/^\/samples\//, ""));
    }
  });

  it("gives every single-format file page a sample", () => {
    for (const page of FORMAT_PAGES.filter((p) => p.mode === "file" && p.slug !== "chatgpt-claude")) {
      expect(page.sample, page.slug).toBeTruthy();
    }
  });

  it("uses the link form only for the website page", () => {
    expect(FORMAT_PAGES.filter((page) => page.mode === "link").map((page) => page.slug)).toEqual(["website"]);
  });

  it("has unique titles and descriptions", () => {
    const titles = FORMAT_PAGES.map((page) => page.title);
    const descriptions = FORMAT_PAGES.map((page) => page.description);
    expect(new Set(titles).size).toBe(titles.length);
    expect(new Set(descriptions).size).toBe(descriptions.length);
  });

  it("keeps the copy rules: no LLM, never 'no AI', never 'nothing is stored'", () => {
    for (const page of FORMAT_PAGES) {
      const copy = `${page.title} ${page.description}`;
      expect(copy, page.slug).not.toMatch(/no AI|no model|nothing is stored/i);
      expect(page.description.length, page.slug).toBeLessThanOrEqual(170);
    }
  });

  it("lists only extensions the family really accepts", () => {
    for (const page of FORMAT_PAGES) {
      // The any-file page spans families; every other page stays inside its own.
      const accepted = limitFamiliesFor(page).flatMap((family) => family.extensions);
      expect(familyOf(page)).toBeDefined();
      for (const ext of page.extensions) expect(accepted, `${page.slug} ${ext}`).toContain(ext);
    }
  });
});

describe("runStepsFor", () => {
  const SITE = "https://site.example.test";

  it("never passes a URL to papyrus convert: the CLI takes paths", () => {
    for (const page of FORMAT_PAGES) {
      const steps = runStepsFor(page, SITE);
      expect(steps.length, page.slug).toBeGreaterThan(0);
      for (const { command } of steps) {
        const convert = /papyrus convert\s+(\S+)/.exec(command);
        if (convert) expect(convert[1], `${page.slug}: ${command}`).not.toMatch(/:\/\//);
      }
    }
  });

  it("converts a file page's own format with -o out/", () => {
    const commands = runStepsFor(findFormatPage("epub")!, SITE).map((step) => step.command);
    expect(commands).toContain("papyrus convert book.epub -o out/");
  });

  it("gives the website page the link trick's plain-Markdown mode and a local download-then-convert", () => {
    const commands = runStepsFor(findFormatPage("website")!, SITE).map((step) => step.command);
    expect(commands).toContain(`curl -L "${SITE}/https://example.com/article?format=md"`);
    // The double slash is normalised by a redirect, so every curl here must follow it.
    for (const command of commands.filter((c) => c.startsWith("curl"))) expect(command).toMatch(/^curl -L /);
    expect(commands).toContain("curl -L -o page.html https://example.com/article");
    expect(commands).toContain("papyrus convert page.html -o out/");
  });
});

describe("the Excel page's copy", () => {
  it("promises what the matrix promises: displayed or stored values", () => {
    const excel = findFormatPage("excel")!;
    expect(excel.description).toContain("displayed or stored values");
    expect(excel.description).not.toMatch(/as displayed/);
  });
});

describe("headingFor", () => {
  it("is '{Name} to Markdown' for a format", () => {
    expect(headingFor(findFormatPage("pdf")!)).toBe("PDF to Markdown");
    expect(headingFor(findFormatPage("powerpoint")!)).toBe("PowerPoint to Markdown");
  });
});

describe("presetFor", () => {
  it("names the format and leads with its sample", () => {
    expect(presetFor(findFormatPage("csv")!)).toEqual({
      label: "CSV",
      sample: { label: "sample.csv", path: "/samples/sample.csv" },
    });
  });

  it("is absent for the any-file page", () => {
    expect(presetFor(findFormatPage("chatgpt-claude")!)).toBeUndefined();
  });
});

describe("limitFamiliesFor", () => {
  it("is the page's own family for a format page", () => {
    expect(limitFamiliesFor(findFormatPage("epub")!).map((f) => f.family)).toEqual(["EPUB"]);
  });

  it("is every supported family with a limit for the any-file page, never the OCR-only ones", () => {
    const families = limitFamiliesFor(findFormatPage("chatgpt-claude")!);
    expect(families.length).toBeGreaterThan(5);
    for (const family of families) expect(family.status).toBe("supported");
  });
});

describe("docsPage", () => {
  it("links the docs site once it is deployed", () => {
    expect(docsPage("formats", "https://docs.example.test/")).toBe("https://docs.example.test/formats");
  });

  it("links the same page on GitHub until then", () => {
    expect(docsPage("formats", undefined)).toMatch(/\/blob\/main\/docs\/formats\.md$/);
  });
});

describe("exampleFor", () => {
  it("has a generated before/after for every page", () => {
    for (const page of FORMAT_PAGES) {
      const example = exampleFor(page, examples);
      expect(example, page.slug).toBeDefined();
      expect(example!.before.length, page.slug).toBeGreaterThan(0);
      expect(example!.after.length, page.slug).toBeGreaterThan(0);
    }
  });

  it("cuts each side to 30 lines", () => {
    for (const [slug, example] of Object.entries(examples as Record<string, { before: string; after: string }>)) {
      expect(example.before.split("\n").length, slug).toBeLessThanOrEqual(30);
      expect(example.after.split("\n").length, slug).toBeLessThanOrEqual(30);
    }
  });
});

describe("exampleTitleFor", () => {
  it.each([
    ["word", "A Word document in, Markdown out."],
    ["excel", "An Excel workbook in, Markdown out."],
    ["powerpoint", "A PowerPoint deck in, Markdown out."],
    ["html", "An HTML page in, Markdown out."],
    ["csv", "A CSV file in, Markdown out."],
    ["json", "A JSON file in, Markdown out."],
  ])("names the %s example with a proper noun", (slug, title) => {
    expect(exampleTitleFor(findFormatPage(slug)!)).toBe(title);
  });

  it("keeps the borrowed examples honest", () => {
    expect(exampleTitleFor(findFormatPage("pdf")!)).toBe("A PDF in, Markdown out.");
    expect(exampleTitleFor(findFormatPage("website")!)).toBe("A web page in, Markdown out.");
    expect(exampleTitleFor(findFormatPage("chatgpt-claude")!)).toBe("A PDF in, Markdown out.");
    expect(exampleTitleFor(findFormatPage("epub")!)).toBe("An EPUB in, Markdown out.");
  });
});

describe("hostedLimitsFor", () => {
  it("states the hosted file ceiling on every file-mode page", () => {
    for (const page of FORMAT_PAGES.filter((p) => p.mode === "file")) {
      expect(hostedLimitsFor(page), page.slug).toContain(`${HOSTED_FILE_LABEL} per file`);
    }
  });

  it("states the PDF page cap where PDFs come in", () => {
    expect(hostedLimitsFor(findFormatPage("pdf")!)).toContain(`first ${HOSTED_PDF_PAGES} pages`);
    expect(hostedLimitsFor(findFormatPage("chatgpt-claude")!)).toContain(`first ${HOSTED_PDF_PAGES} pages of a PDF`);
    expect(hostedLimitsFor(findFormatPage("word")!)).not.toMatch(/pages/);
  });

  it("gives the website page the link limits, not the HTML upload limit", () => {
    const text = hostedLimitsFor(findFormatPage("website")!);
    expect(text).toContain("public addresses only");
    expect(text).toContain("15 seconds");
    expect(text).toContain("3 redirects");
    expect(text).toContain(`up to ${HOSTED_FILE_LABEL}`);
    expect(text).toContain(`a linked PDF converts its first ${HOSTED_PDF_PAGES} pages.`);
    expect(text).not.toContain("per file");
  });

  it("never shows the 50 MB local ceiling as the site's", () => {
    for (const page of FORMAT_PAGES) expect(hostedLimitsFor(page), page.slug).not.toMatch(/50 MB/);
  });
});

describe("localLimitsOf", () => {
  it("keeps the matrix text, or its local part when it states both", () => {
    expect(localLimitsOf(familyOf(findFormatPage("word")!))).toBe("50 MB per file.");
    expect(localLimitsOf(familyOf(findFormatPage("pdf")!))).toBe("2,000 pages (PAPYRUS_MAX_PDF_PAGES).");
  });
});

describe("hostedLimitForFamily", () => {
  it("states the site's ceiling for each format it takes, and nothing for the rest", () => {
    const named = (name: string) => formats.families.find((f) => f.family === name)!;
    expect(hostedLimitForFamily(named("PDF (digital)"))).toBe(`${HOSTED_FILE_LABEL} per file and the first ${HOSTED_PDF_PAGES} pages.`);
    expect(hostedLimitForFamily(named("Word (DOCX)"))).toBe(`${HOSTED_FILE_LABEL} per file.`);
    expect(hostedLimitForFamily(named("PDF (scanned)"))).toBeNull();
    expect(hostedLimitForFamily(named("Audio and video"))).toBeNull();
  });
});
