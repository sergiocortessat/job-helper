import { describe, expect, it } from "vitest";
import { shortTitle } from "../../../features/jobs/utils/short-title";

describe("the short title of a message", () => {
  it("keeps a title of 60 characters whole", () => {
    const title = "a".repeat(60);
    expect(shortTitle(title)).toBe(title);
  });

  it("cuts one long word at 60 characters and ends it in an ellipsis", () => {
    expect(shortTitle("a".repeat(80))).toBe(`${"a".repeat(60)}…`);
  });

  it("cuts at the last word that fits, never inside a word", () => {
    const title = Array.from({ length: 20 }, (_, index) => `word${index}`).join(" ");
    const result = shortTitle(title);
    expect(result.endsWith("…")).toBe(true);
    const kept = result.slice(0, -1);
    expect(kept.length).toBeLessThanOrEqual(60);
    expect(title.startsWith(kept)).toBe(true);
    expect(title.charAt(kept.length)).toBe(" ");
  });

  it("drops the comma or dash that joined the word after the cut", () => {
    const title = `${"a".repeat(55)}, ${"b".repeat(20)}`;
    expect(shortTitle(title)).toBe(`${"a".repeat(55)}…`);
  });
});
