import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import NavAccountLink from "./NavAccountLink";

describe("the nav account link", () => {
  it("renders Sign in to /dashboard on the server and before mount, so the page stays static", () => {
    const html = renderToStaticMarkup(createElement(NavAccountLink));
    expect(html).toContain('href="/dashboard"');
    expect(html).toContain("Sign in");
    expect(html).not.toContain("Dashboard");
  });
});

import ClearStaleHint from "./ClearStaleHint";
describe("the stale-hint cleaner", () => {
  it("renders nothing", () => {
    expect(renderToStaticMarkup(createElement(ClearStaleHint))).toBe("");
  });
});
