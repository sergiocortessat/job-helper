import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { COUNTRIES, LANGUAGES, REGIONS, WORKPLACES } from "@/features/profiles/constants/codes";
import en from "../../../locales/en.json" with { type: "json" };

// The lists are read from the backend files, so a change there fails this test until the web app follows.
const backend = (...path: string[]) =>
  readFileSync(join(import.meta.dirname, "../../../../backend/src/job_helper", ...path), "utf8");

/** The codes in the string of COUNTRY_CODES in countries.py. */
function backendCountries(): string[] {
  const block = /COUNTRY_CODES[^=]*=\s*frozenset\(\s*\(([\s\S]*?)\)\.split\(\)/.exec(
    backend("domain", "countries.py"),
  );
  return (block?.[1] ?? "").match(/[A-Z]{2}/g) ?? [];
}

/** The ISO 639-1 code (the third quoted field) of each Language in languages.py. */
function backendLanguages(): string[] {
  return [
    ...backend("domain", "languages.py").matchAll(/Language\("[^"]*", "[^"]*", "([a-z]{2})"\)/g),
  ].map((match) => match[1]);
}

/** The tuple of regions in rules.py, such as "europe". */
function backendRegions(): string[] {
  const block = /REGIONS: tuple\[str, \.\.\.\] = \(([\s\S]*?)\)/.exec(
    backend("domain", "profiles", "rules.py"),
  );
  return [...(block?.[1] ?? "").matchAll(/"([^"]+)"/g)].map((match) => match[1]);
}

/** The tuple of workplaces in workplace.py. */
function backendWorkplaces(): string[] {
  const line = /WORKPLACES: tuple\[str, \.\.\.\] = \(([^)]*)\)/.exec(
    backend("domain", "workplace.py"),
  );
  return [...(line?.[1] ?? "").matchAll(/"([^"]+)"/g)].map((match) => match[1]);
}

describe("codes of the web app and the backend", () => {
  it("has the same countries as the backend, and no others", () => {
    const backendList = backendCountries();
    expect(backendList.length).toBeGreaterThan(200);
    expect([...COUNTRIES].sort()).toEqual([...backendList].sort());
  });

  it("has the same languages as the backend, and no others", () => {
    expect(backendLanguages()).toHaveLength(16);
    expect([...LANGUAGES].sort()).toEqual(backendLanguages().sort());
  });

  it("has the same regions as the backend, in the same order", () => {
    expect(backendRegions()).toHaveLength(7);
    expect([...REGIONS]).toEqual(backendRegions());
  });

  it("has the same workplaces as the backend, in the same order", () => {
    expect([...WORKPLACES]).toEqual(backendWorkplaces());
  });
});

describe("every code has a name", () => {
  it.each(COUNTRIES)("country %s has an English name", (code) => {
    const name = new Intl.DisplayNames("en", { type: "region" }).of(code);
    expect(name).toBeTruthy();
    expect(name).not.toBe(code);
  });

  it.each(LANGUAGES)("language %s has an English name", (code) => {
    const name = new Intl.DisplayNames("en", { type: "language" }).of(code);
    expect(name).toBeTruthy();
    expect(name).not.toBe(code);
  });

  it.each(REGIONS)("region %s has a text", (code) => {
    expect(en.ProfileForm.regions).toHaveProperty(code);
    expect(en.ProfileTitle.regions).toHaveProperty(code);
  });

  it("has a text for the worldwide choice too", () => {
    expect(en.ProfileForm.regions.worldwide).toBeTruthy();
  });

  it.each(WORKPLACES)("workplace %s has a text", (code) => {
    expect(en.ProfileForm.workplaces).toHaveProperty(code);
    expect(en.ProfileTitle.workplace).toHaveProperty(code);
  });
});
