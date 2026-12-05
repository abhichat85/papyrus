import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import AccessRequestForm from "./AccessRequestForm";

const action = async () => ({});
const render = (email: string | null) => renderToStaticMarkup(createElement(AccessRequestForm, { action, email, submitLabel: "Request access" }));

describe("the access request form", () => {
  it("labels the editable email as where we reply, and shows the email invites match", () => {
    const html = render("ada@example.com");
    expect(html).toContain("Reply-to email");
    expect(html).toContain('value="ada@example.com"');
    expect(html).toContain("Invites are matched to <strong>ada@example.com</strong>");
    expect(html).toContain('aria-describedby="invite-match"');
  });

  it("says so when the GitHub account has no verified email", () => {
    const html = render(null);
    expect(html).toContain("Reply-to email");
    expect(html).toContain("no verified primary email");
    expect(html).not.toContain("Invites are matched to");
  });
});
