import { describe, expect, it } from "vitest";
import { friendlyError } from "./engine-errors";

describe("friendlyError", () => {
  it("turns the library's text into a plain sentence", () => {
    expect(friendlyError("parse_error", "Could not open PDF: Failed to open stream")).toBe(
      "This PDF could not be opened. It may be damaged or password-protected.",
    );
    expect(friendlyError("parse_error", "Could not open Word document: File is not a zip file")).toBe(
      "This Word document could not be opened. It may be damaged.",
    );
    expect(friendlyError("parse_error", "Malformed delimited data: field larger than field limit (131072)")).not.toContain("131072");
  });

  it("keeps only the summary of any other parse error with library detail", () => {
    expect(friendlyError("parse_error", "Could not decode thing: 'utf-8' codec can't decode byte 0xff")).toBe("Could not decode thing.");
  });

  it("leaves messages that are already plain, and other codes, alone", () => {
    expect(friendlyError("parse_error", "PDF is password-protected.")).toBe("PDF is password-protected.");
    expect(friendlyError("file_too_large", "File is 9 MB; the limit is 4 MB.")).toBe("File is 9 MB; the limit is 4 MB.");
    expect(friendlyError(undefined, "Conversion failed.")).toBe("Conversion failed.");
  });
});
