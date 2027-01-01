import { describe, expect, it } from "vitest";
import { matchNames } from "@/lib/match-names";
import { addValues, splitValues } from "@/lib/tag-values";

const options = [
  { label: "Spanish" },
  { label: "English" },
  { label: "Basque" },
  { label: "Catalán" },
  { label: "Catalan" },
  { label: "Sueco" },
];
const labels = (list: readonly { label: string }[]) => list.map((option) => option.label);

describe("matchNames", () => {
  it("shows all the names, as they are, with nothing typed", () => {
    expect(matchNames(options, "", "en")).toBe(options);
    expect(matchNames(options, "   ", "en")).toBe(options);
  });

  it("puts the names that start with the text first", () => {
    expect(labels(matchNames(options, "sp", "en"))).toEqual(["Spanish"]);
    expect(labels(matchNames(options, "an", "en"))).toEqual(["Catalan", "Catalán", "Spanish"]);
    expect(labels(matchNames([{ label: "Bca" }, { label: "Cab" }], "ca", "en"))).toEqual([
      "Cab",
      "Bca",
    ]);
  });

  it("orders the starting names before the others, each group alphabetically", () => {
    const found = matchNames(
      [{ label: "Xanadu" }, { label: "Bash" }, { label: "Ash" }, { label: "Abacus" }],
      "a",
      "en",
    );
    expect(labels(found)).toEqual(["Abacus", "Ash", "Bash", "Xanadu"]);
  });

  it("does not count accents, so a name without them is found", () => {
    expect(labels(matchNames(options, "catalan", "en"))).toEqual(["Catalan", "Catalán"]);
    expect(labels(matchNames(options, "SUECO", "es"))).toEqual(["Sueco"]);
  });

  it("does not count punctuation or outer spaces", () => {
    expect(labels(matchNames([{ label: "Co-op" }, { label: "Coop" }], " co-op ", "en"))).toEqual([
      "Co-op",
      "Coop",
    ]);
  });

  it("finds nothing when no name holds the text", () => {
    expect(matchNames(options, "zulu", "en")).toEqual([]);
  });
});

describe("splitValues", () => {
  it("splits on commas and line breaks", () => {
    expect(splitValues("python, sql\nreact\r\nvue", true)).toEqual([
      "python",
      " sql",
      "react",
      "vue",
    ]);
  });

  it("does not split on commas when a comma is part of the value", () => {
    expect(splitValues("Acme, Inc.\nGlobex", false)).toEqual(["Acme, Inc.", "Globex"]);
  });

  it("gives one empty part for blank text, which adds nothing later", () => {
    expect(splitValues("", true)).toEqual([""]);
  });

  it("drops the empty parts between repeated separators", () => {
    expect(splitValues("a,,b\n\nc", true)).toEqual(["a", "b", "c"]);
  });
});

describe("addValues", () => {
  it("adds each text, trimmed", () => {
    expect(addValues([], ["  python ", "sql"]).values).toEqual(["python", "sql"]);
  });

  it("adds nothing for blank texts", () => {
    const result = addValues(["go"], ["", "   "]);
    expect(result.values).toEqual(["go"]);
    expect(result.added).toEqual([]);
    expect(result.repeated).toEqual([]);
  });

  it("does not add a value again, ignoring case and outer spaces", () => {
    const result = addValues(["Python"], [" python ", "PYTHON"]);
    expect(result.values).toEqual(["Python"]);
    expect(result.repeated).toEqual(["python", "PYTHON"]);
  });

  it("does not repeat a value inside the same texts", () => {
    const result = addValues([], ["sql", "SQL"]);
    expect(result.values).toEqual(["sql"]);
    expect(result.repeated).toEqual(["SQL"]);
  });

  it("keeps the values that were there, in their order", () => {
    expect(addValues(["b", "a"], ["c"]).values).toEqual(["b", "a", "c"]);
  });

  it("keeps a company with a comma as one value", () => {
    const [name] = splitValues("Acme, Inc.", false);
    expect(addValues([], [name]).values).toEqual(["Acme, Inc."]);
  });
});
