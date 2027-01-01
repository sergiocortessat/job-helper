import { createTranslator } from "next-intl";
import { describe, expect, it } from "vitest";
import { titleSentence } from "@/features/profiles/utils/title-sentence";
import en from "../../../locales/en.json" with { type: "json" };
import { profileOf } from "../helpers/profile-fixtures";

const t = createTranslator({ locale: "en", messages: en, namespace: "ProfileTitle" });
// The names of countries, as the browser gives them, for the countries without a text of their own.
const countryName = (code: string) =>
  new Intl.DisplayNames("en", { type: "region" }).of(code) ?? code;
const sentence = (patch: Parameters<typeof profileOf>[0]) =>
  titleSentence(profileOf(patch), t as never, countryName, "en");

const area = (regions: string[], countries: string[] = [], worldwide = false) => ({
  search_areas: { worldwide, regions, countries },
});
const titles = (...names: string[]) => ({
  job_titles: names.map((title) => ({ title, synonyms: [] })),
});
const workplace = (...codes: string[]) => ({
  filters: { ...profileOf().filters, workplace: codes },
});

describe("job titles in the title", () => {
  it("names one job title", () => {
    expect(sentence({ ...titles("Data analyst"), ...workplace(), ...area(["europe"]) })).toBe(
      "Data analyst, in Europe",
    );
  });

  it("joins two job titles with 'and'", () => {
    expect(sentence({ ...titles("A", "B"), ...workplace(), ...area(["europe"]) })).toBe(
      "A and B, in Europe",
    );
  });

  it("names the first of three or more and the number of the others", () => {
    expect(sentence({ ...titles("A", "B", "C"), ...workplace(), ...area(["europe"]) })).toBe(
      "A and 2 others, in Europe",
    );
    expect(
      sentence({ ...titles("A", "B", "C", "D", "E"), ...workplace(), ...area(["europe"]) }),
    ).toBe("A and 4 others, in Europe");
  });
});

describe("workplaces in the title", () => {
  const job = titles("A");
  const places = area(["europe"]);

  it("leaves the workplace part out when none is chosen", () => {
    expect(sentence({ ...job, ...workplace(), ...places })).toBe("A, in Europe");
  });

  it("names one workplace", () => {
    expect(sentence({ ...job, ...workplace("remote"), ...places })).toBe("A, remote, in Europe");
  });

  it("names two workplaces with 'or'", () => {
    expect(sentence({ ...job, ...workplace("remote", "hybrid"), ...places })).toBe(
      "A, remote or hybrid, in Europe",
    );
  });

  it("names three workplaces in the order of the form", () => {
    expect(sentence({ ...job, ...workplace("on_site", "remote", "hybrid"), ...places })).toBe(
      "A, remote, hybrid or on site, in Europe",
    );
  });
});

describe("places in the title", () => {
  const job = titles("A");

  it("names the whole world", () => {
    expect(sentence({ ...job, ...workplace("remote"), ...area([], [], true) })).toBe(
      "A, remote, anywhere in the world",
    );
  });

  it("names regions, then countries, each with an article where the text needs one", () => {
    expect(sentence({ ...job, ...workplace(), ...area(["middle_east", "europe"], ["US"]) })).toBe(
      "A, in Europe, the Middle East and the United States",
    );
  });

  it("names only countries, sorted by name", () => {
    expect(sentence({ ...job, ...workplace(), ...area([], ["NL", "AD"]) })).toBe(
      "A, in Andorra and the Netherlands",
    );
  });

  it("names up to three places in full", () => {
    expect(sentence({ ...job, ...workplace(), ...area(["europe", "asia"], ["NL"]) })).toBe(
      "A, in Europe, Asia and the Netherlands",
    );
  });

  it("keeps the order of the form for regions, and counts the others past two", () => {
    expect(
      sentence({ ...job, ...workplace(), ...area(["africa", "asia", "oceania", "europe"]) }),
    ).toBe("A, in Europe, Africa and 2 others");
  });
});
