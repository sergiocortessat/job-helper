import { describe, expect, it } from "vitest";
import type { ProfileFormValues } from "@/features/profiles/types/profile-form";
import { checkProfile } from "@/features/profiles/utils/form-schema";
import { toFormValues } from "@/features/profiles/utils/to-form-values";

/** A form that passes every check, so one test can break one thing. */
function valid(patch: Partial<ProfileFormValues> = {}): ProfileFormValues {
  return {
    ...toFormValues(),
    name: "Sample profile",
    resumeId: "resume-1",
    workCountry: "ES",
    jobTitles: [{ title: "Data analyst", synonyms: { values: [], draft: "" } }],
    ...patch,
  };
}
const paths = (values: ProfileFormValues) =>
  checkProfile(values).map((p) => `${p.path}:${p.message}`);

describe("checks before sending", () => {
  it("passes a complete form", () => {
    expect(checkProfile(valid())).toEqual([]);
  });

  it.each([
    ["an empty name", { name: "   " }, "name:nameEmpty"],
    ["a name of 101 characters", { name: "a".repeat(101) }, "name:nameLong"],
    ["a missing CV", { resumeId: "" }, "resumeId:cvEmpty"],
    ["no job title", { jobTitles: [] }, "jobTitles:noTitle"],
    [
      "a blank job title",
      { jobTitles: [{ title: " ", synonyms: { values: [], draft: "" } }] },
      "jobTitles.0.title:titleEmpty",
    ],
    ["no area", { regions: [] }, "regions:noArea"],
  ])("stops %s", (_case, patch, expected) => {
    expect(paths(valid(patch as Partial<ProfileFormValues>))).toContain(expected);
  });

  it("accepts a form without a country, which is optional", () => {
    expect(checkProfile(valid({ workCountry: "" }))).toEqual([]);
    expect(paths(valid({ workCountry: "" })).some((path) => path.startsWith("workCountry"))).toBe(
      false,
    );
  });

  it("accepts a name of exactly 100 characters", () => {
    expect(checkProfile(valid({ name: "a".repeat(100) }))).toEqual([]);
  });

  it("counts the characters of a name, not its bytes", () => {
    expect(checkProfile(valid({ name: "ñ".repeat(100) }))).toEqual([]);
    expect(paths(valid({ name: "ñ".repeat(101) }))).toContain("name:nameLong");
  });

  it("accepts the whole world as an area", () => {
    expect(checkProfile(valid({ regions: [], worldwide: true }))).toEqual([]);
  });

  it("accepts a country as an area, with no region", () => {
    expect(checkProfile(valid({ regions: [], countries: { values: ["ES"], draft: "" } }))).toEqual(
      [],
    );
  });

  it("reports every problem at once", () => {
    const found = paths(valid({ name: "", resumeId: "", regions: [], jobTitles: [] }));
    expect(found).toEqual(
      expect.arrayContaining([
        "name:nameEmpty",
        "resumeId:cvEmpty",
        "regions:noArea",
        "jobTitles:noTitle",
      ]),
    );
  });
});

describe("the age in days", () => {
  it.each(["", "   "])("accepts %j as no limit", (days) => {
    expect(checkProfile(valid({ maxOfferAgeDays: days }))).toEqual([]);
  });

  it.each(["1", " 14 ", "36500", "0001"])("accepts %j", (days) => {
    expect(checkProfile(valid({ maxOfferAgeDays: days }))).toEqual([]);
  });

  it.each([
    ["letters", "abc"],
    ["a decimal", "1.5"],
    ["zero", "0"],
    ["36501", "36501"],
    ["a sign", "-3"],
    ["an exponent", "1e3"],
    ["a space inside", "1 4"],
  ])("rejects %s", (_case, days) => {
    expect(paths(valid({ maxOfferAgeDays: days }))).toContain("maxOfferAgeDays:days");
  });
});

describe("text typed and not added", () => {
  it("stops a country typed but not chosen from the list", () => {
    expect(paths(valid({ countries: { values: [], draft: "Narnia" } }))).toContain(
      "countries:unknownName",
    );
  });

  it("stops a language typed but not chosen from the list", () => {
    expect(paths(valid({ acceptedLanguages: { values: [], draft: "Klingon" } }))).toContain(
      "acceptedLanguages:unknownName",
    );
  });

  it("does not stop a box of free values with text left in it", () => {
    expect(
      checkProfile(valid({ excludedTechnologies: { values: [], draft: "Fakeware" } })),
    ).toEqual([]);
  });
});
