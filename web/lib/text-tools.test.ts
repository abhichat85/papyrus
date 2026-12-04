import { describe, expect, it } from "vitest";
import {
  cleanPdfText,
  convertCase,
  csvToJson,
  diffLines,
  findAndReplace,
  formatJson,
  jsonToCsv,
  parseCsv,
  removeDuplicateLines,
  sortLines,
  splitForContext,
  textStats,
  toMarkdownTable,
} from "./text-tools";

describe("textStats", () => {
  it("counts words, sentences and paragraphs", () => {
    const stats = textStats("One two three. Four five!\n\nSix seven?");
    expect(stats.words).toBe(7);
    expect(stats.sentences).toBe(3);
    expect(stats.paragraphs).toBe(2);
  });

  it("is all zeros for empty text", () => {
    expect(textStats("   ")).toMatchObject({ words: 0, sentences: 0, paragraphs: 0 });
  });
});

describe("convertCase", () => {
  it("keeps small words lowercase in title case, except the first", () => {
    expect(convertCase("the lord of the rings", "title")).toBe("The Lord of the Rings");
  });

  it("splits camelCase input into snake and kebab case", () => {
    expect(convertCase("parseHttpResponse now", "snake")).toBe("parse_http_response_now");
    expect(convertCase("Hello World", "kebab")).toBe("hello-world");
    expect(convertCase("hello big world", "camel")).toBe("helloBigWorld");
  });

  it("capitalises each sentence", () => {
    expect(convertCase("FIRST ONE. second one", "sentence")).toBe("First one. Second one");
  });
});

describe("removeDuplicateLines", () => {
  it("keeps the first copy and reports how many went", () => {
    const result = removeDuplicateLines("a\nB\nb\na", { ignoreCase: true, trim: true, dropEmpty: false });
    expect(result).toEqual({ text: "a\nB", removed: 2 });
  });
});

describe("sortLines", () => {
  it("sorts naturally so 10 comes after 9", () => {
    expect(sortLines("item 10\nitem 9\nitem 1", "natural", { descending: false, dropEmpty: true })).toBe(
      "item 1\nitem 9\nitem 10",
    );
  });

  it("shuffles deterministically with a given random source", () => {
    const lines = "a\nb\nc\nd";
    const out = sortLines(lines, "shuffle", { descending: false, dropEmpty: false }, () => 0);
    expect(out.split("\n").sort()).toEqual(["a", "b", "c", "d"]);
    expect(out).not.toBe(lines);
  });
});

describe("findAndReplace", () => {
  it("treats the pattern as plain text unless regex is on", () => {
    expect(findAndReplace("a.b a.b", "a.b", "x", { regex: false, caseSensitive: true, wholeWord: false })).toEqual({
      text: "x x",
      count: 2,
    });
  });

  it("supports capture groups in regex mode", () => {
    const out = findAndReplace("2024-12-05", "(\\d+)-(\\d+)-(\\d+)", "$3/$2/$1", {
      regex: true,
      caseSensitive: true,
      wholeWord: false,
    });
    expect(out.text).toBe("05/12/2024");
  });

  it("keeps a dollar sign literal in plain mode", () => {
    expect(findAndReplace("cost", "cost", "$5", { regex: false, caseSensitive: true, wholeWord: false }).text).toBe("$5");
  });

  it("reports a broken regex instead of throwing", () => {
    const { error } = findAndReplace("x", "(", "", { regex: true, caseSensitive: true, wholeWord: false });
    expect(error).toBeTruthy();
    expect(error).not.toMatch(/^\//); // the engine's own /pattern/flags prefix is noise
  });
});

describe("diffLines", () => {
  it("marks added and removed lines around shared ones", () => {
    const diff = diffLines("a\nb\nc", "a\nx\nc");
    expect(diff).toEqual([
      { kind: "same", text: "a" },
      { kind: "removed", text: "b" },
      { kind: "added", text: "x" },
      { kind: "same", text: "c" },
    ]);
  });

  it("refuses inputs past the line limit with a message", () => {
    expect(diffLines("a\n".repeat(10), "b", 5)).toHaveProperty("error");
  });
});

describe("cleanPdfText", () => {
  it("rejoins lines and hyphenated words, keeps paragraphs, drops page numbers", () => {
    const pasted = "The quick brown fox jumps over a lazy\ndog and repre-\nsents nothing.\n\n12\n\nNext paragraph.";
    expect(cleanPdfText(pasted, { joinLines: true, dehyphenate: true, dropPageNumbers: true })).toBe(
      "The quick brown fox jumps over a lazy dog and represents nothing.\n\nNext paragraph.",
    );
  });
});

describe("splitForContext", () => {
  it("keeps every chunk within the budget and loses no words", () => {
    const text = Array.from({ length: 40 }, (_, i) => `Paragraph ${i} has some words in it to fill space.`).join("\n\n");
    const chunks = splitForContext(text, 100);
    expect(chunks.length).toBeGreaterThan(1);
    for (const chunk of chunks) expect(chunk.length / 4).toBeLessThanOrEqual(100);
    expect(chunks.join(" ").split(/\s+/).length).toBe(text.split(/\s+/).length);
  });
});

describe("CSV", () => {
  it("parses quotes, doubled quotes and newlines inside fields", () => {
    expect(parseCsv('name,quote\n"Smith, J","He said ""hi""\nthen left"\n')).toEqual([
      ["name", "quote"],
      ["Smith, J", 'He said "hi"\nthen left'],
    ]);
  });

  it("detects tabs", () => {
    expect(parseCsv("a\tb\n1\t2")).toEqual([
      ["a", "b"],
      ["1", "2"],
    ]);
  });

  it("right-aligns numeric columns and escapes pipes in Markdown", () => {
    expect(toMarkdownTable([["Item", "Cost"], ["a|b", "1,200"]], true)).toBe(
      "| Item | Cost |\n| --- | ---: |\n| a\\|b | 1,200 |",
    );
  });

  it("round-trips through JSON", () => {
    const json = csvToJson(parseCsv("id,ok,name\n1,true,Ann\n2,false,"), true);
    expect(JSON.parse(json)).toEqual([
      { id: 1, ok: true, name: "Ann" },
      { id: 2, ok: false, name: null },
    ]);
    expect(jsonToCsv('[{"a":1,"b":"x,y"},{"a":2,"c":true}]').csv).toBe('a,b,c\n1,"x,y",\n2,,true');
  });
});

describe("formatJson", () => {
  it("pretty-prints with sorted keys", () => {
    expect(formatJson('{"b":1,"a":{"d":2,"c":3}}', "pretty", { indent: 2, sortKeys: true }).text).toBe(
      '{\n  "a": {\n    "c": 3,\n    "d": 2\n  },\n  "b": 1\n}',
    );
  });

  it("says where the JSON breaks", () => {
    const result = formatJson('{\n  "a": 1,\n  "b": \n}', "pretty", { indent: 2, sortKeys: false });
    expect(result.error).toMatch(/line \d+, column \d+/);
  });
});

describe("jsonErrorOffset", () => {
  it("points at the first character that breaks the JSON", async () => {
    const { jsonErrorOffset } = await import("./text-tools");
    expect(jsonErrorOffset('{"a": 1,}')).toBe(8);
    expect(jsonErrorOffset('[1, 2] x')).toBe(7);
    expect(jsonErrorOffset('{"a": tru}')).toBe(6);
    expect(jsonErrorOffset('{"a": [1, {"b": null}]}')).toBeNull();
  });
});
