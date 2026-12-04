import { describe, expect, it } from "vitest";
import { formatCitation, plain, type Source } from "./citation";

const article: Source = {
  type: "article",
  authors: "Vaswani, Ashish\nShazeer, Noam\nParmar, Niki",
  year: "2017",
  title: "Attention is all you need",
  container: "Advances in Neural Information Processing Systems",
  volume: "30",
  issue: "",
  pages: "5998-6008",
  publisher: "",
  url: "",
};

const book: Source = {
  type: "book",
  authors: "Kahneman, Daniel",
  year: "2011",
  title: "Thinking, fast and slow",
  container: "",
  volume: "",
  issue: "",
  pages: "",
  publisher: "Farrar, Straus and Giroux",
  url: "",
};

describe("APA 7", () => {
  it("formats a journal article with an ampersand before the last author", () => {
    expect(formatCitation(article, "apa")).toBe(
      "Vaswani, A., Shazeer, N., & Parmar, N. (2017). Attention is all you need. *Advances in Neural Information Processing Systems*, *30*, 5998–6008.",
    );
  });

  it("italicises a book title and ends with the publisher", () => {
    expect(formatCitation(book, "apa")).toBe("Kahneman, D. (2011). *Thinking, fast and slow*. Farrar, Straus and Giroux.");
  });

  it("uses n.d. for a missing year and moves the title forward without an author", () => {
    const page: Source = { ...book, type: "webpage", authors: "", year: "", title: "Style guide", container: "Example Org", url: "https://example.org/style" };
    expect(formatCitation(page, "apa")).toBe("*Style guide*. (n.d.). Example Org. https://example.org/style");
  });

  it("writes two authors with a comma and an ampersand", () => {
    expect(formatCitation({ ...book, authors: "Smith, Jo Ann\nLee, Kim" }, "apa").startsWith("Smith, J. A., & Lee, K. (2011)")).toBe(true);
  });
});

describe("MLA 9", () => {
  it("uses et al. from three authors and labels volume and pages", () => {
    expect(formatCitation(article, "mla")).toBe(
      "Vaswani, Ashish, et al. “Attention is all you need.” *Advances in Neural Information Processing Systems*, vol. 30, 2017, pp. 5998–6008.",
    );
  });

  it("puts publisher then year for a book", () => {
    expect(formatCitation(book, "mla")).toBe("Kahneman, Daniel. *Thinking, fast and slow*. Farrar, Straus and Giroux, 2011.");
  });
});

it("strips the italics markers for plain text", () => {
  expect(plain("*Title.* Publisher.")).toBe("Title. Publisher.");
});
