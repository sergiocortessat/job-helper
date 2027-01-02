import { describe, expect, it } from "vitest";
import { textBlocks } from "../../../features/jobs/utils/offer-text";
import { isWebLink } from "../../../features/jobs/utils/safe-link";
import { shortTitle } from "../../../features/jobs/utils/short-title";

describe("offer text", () => {
  it("keeps HTML and script as plain text, never as markup", () => {
    const text =
      '<script>alert("x")</script>\n<b>Bold</b> and <a href="https://evil.example">link</a>';
    const blocks = textBlocks(text);

    expect(blocks).toEqual([
      { kind: "paragraph", text: '<script>alert("x")</script>', heading: false },
      {
        kind: "paragraph",
        text: '<b>Bold</b> and <a href="https://evil.example">link</a>',
        heading: false,
      },
    ]);
  });

  it("joins the lines that start with a dash into one list", () => {
    const blocks = textBlocks("Intro sentence.\n- First\n- Second\nClosing sentence.");

    expect(blocks.map((block) => block.kind)).toEqual(["paragraph", "list", "paragraph"]);
    expect(blocks[1]).toEqual({ kind: "list", items: ["First", "Second"] });
  });

  it("draws a short line before a list as a heading, with its words unchanged", () => {
    const [heading] = textBlocks("Requirements\n- Python\n- SQL");

    expect(heading).toEqual({ kind: "paragraph", text: "Requirements", heading: true });
  });

  it("draws a lone line that ends in a colon between paragraphs as a heading", () => {
    const blocks = textBlocks("First paragraph.\n\nWhat you get:\n\nSecond paragraph.");

    expect(blocks[1]).toMatchObject({ text: "What you get:", heading: true });
  });

  it("does not draw a normal sentence, a long line or a list item as a heading", () => {
    const long = `${"word ".repeat(17).trim()}:`;
    const blocks = textBlocks(`A normal sentence.\n\n${long}\n\nAnother one.`);

    expect(blocks.every((block) => block.kind !== "paragraph" || !block.heading)).toBe(true);
  });
});

describe("web links", () => {
  it("accepts only http and https addresses, unchanged", () => {
    expect(isWebLink("https://example.com/job?id=1")).toBe(true);
    expect(isWebLink("http://example.com")).toBe(true);
  });

  it("refuses script, data, relative and padded addresses", () => {
    expect(isWebLink("javascript:alert(1)")).toBe(false);
    expect(isWebLink("data:text/html,hi")).toBe(false);
    expect(isWebLink("/relative/path")).toBe(false);
    expect(isWebLink(" https://example.com")).toBe(false);
  });
});

describe("short titles in messages", () => {
  it("keeps a title of 60 characters whole", () => {
    const title = "a".repeat(60);

    expect(shortTitle(title)).toBe(title);
  });

  it("cuts a longer title at a word and ends it in an ellipsis", () => {
    const title = "Senior Python backend engineer for remote data platform teams in Europe";
    const cut = shortTitle(title);

    expect(cut.endsWith("…")).toBe(true);
    expect(cut.length).toBeLessThanOrEqual(61);
    expect(title.startsWith(cut.slice(0, -1))).toBe(true);
    expect(title.charAt(cut.length - 1)).toBe(" ");
  });
});
