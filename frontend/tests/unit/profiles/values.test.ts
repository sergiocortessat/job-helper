import { describe, expect, it } from "vitest";
import { COUNTRIES, LANGUAGES } from "@/features/profiles/constants/codes";
import type { ProfileFormValues } from "@/features/profiles/types/profile-form";
import { checkProfile } from "@/features/profiles/utils/form-schema";
import { toFormValues } from "@/features/profiles/utils/to-form-values";
import { addDrafts, type Lists, toRequest } from "@/features/profiles/utils/to-request";
import { profileOf } from "../helpers/profile-fixtures";

const lists: Lists = {
  locale: "en",
  languages: LANGUAGES.map((code) => ({
    value: code,
    label: new Intl.DisplayNames("en", { type: "language" }).of(code) ?? code,
  })),
  countries: COUNTRIES.map((code) => ({
    value: code,
    label: new Intl.DisplayNames("en", { type: "region" }).of(code) ?? code,
  })),
};

/** A new profile, filled in: what a person types before saving. */
function filled(patch: Partial<ProfileFormValues> = {}): ProfileFormValues {
  return {
    ...toFormValues(),
    name: "Sample profile",
    resumeId: "resume-1",
    workCountry: "ES",
    jobTitles: [{ title: "Data analyst", synonyms: { values: [], draft: "" } }],
    ...patch,
  };
}

describe("a new profile with no country", () => {
  it("sends null for the country and leaves the other fields", () => {
    const sent = toRequest(addDrafts(filled({ workCountry: "" }), lists));

    expect(sent.work_country).toBeNull();
    expect(sent.name).toBe("Sample profile");
    expect(sent.resume_id).toBe("resume-1");
  });
});

describe("a saved profile goes to the form and back unchanged", () => {
  it("keeps every field of a full profile", () => {
    const saved = profileOf();
    const sent = toRequest(addDrafts(toFormValues(saved), lists));

    expect(sent).toEqual({
      name: saved.name,
      resume_id: saved.resume_id,
      work_country: saved.work_country,
      job_titles: saved.job_titles,
      filters: saved.filters,
      search_areas: saved.search_areas,
      looking_for: saved.looking_for,
    });
  });

  it("keeps the places and workplaces in the order of the form, not of the API", () => {
    const saved = profileOf({
      filters: { ...profileOf().filters, workplace: ["on_site", "remote"] },
      search_areas: { worldwide: false, regions: ["oceania", "europe"], countries: [] },
    });
    const sent = toRequest(addDrafts(toFormValues(saved), lists));

    expect(sent.filters.workplace).toEqual(["remote", "on_site"]);
    expect(sent.search_areas.regions).toEqual(["europe", "oceania"]);
  });

  it("keeps a whole-world profile as it is", () => {
    const saved = profileOf({ search_areas: { worldwide: true, regions: [], countries: [] } });
    expect(toRequest(addDrafts(toFormValues(saved), lists)).search_areas).toEqual(
      saved.search_areas,
    );
  });

  it("keeps an empty age as no limit, and a number as it is", () => {
    const none = profileOf({ filters: { ...profileOf().filters, max_offer_age_days: null } });
    expect(toRequest(addDrafts(toFormValues(none), lists)).filters.max_offer_age_days).toBeNull();
    expect(toRequest(addDrafts(toFormValues(profileOf()), lists)).filters.max_offer_age_days).toBe(
      14,
    );
  });
});

describe("a new profile", () => {
  it("starts with Europe and nothing else chosen", () => {
    const values = toFormValues();
    expect(values.regions).toEqual(["europe"]);
    expect(values.worldwide).toBe(false);
    expect(values.countries.values).toEqual([]);
    expect(values.workplace).toEqual([]);
    expect(values.name).toBe("");
    expect(values.resumeId).toBe("");
    expect(values.workCountry).toBe("");
    expect(values.acceptedLanguages.values).toEqual([]);
  });

  it("starts with one empty job title", () => {
    expect(toFormValues().jobTitles).toEqual([{ title: "", synonyms: { values: [], draft: "" } }]);
  });

  it("sends the typed text that was not added yet", () => {
    const values = filled({
      excludedTechnologies: { values: ["Fakeware"], draft: " Sample tool, Fakeware " },
      acceptedLanguages: { values: [], draft: "german" },
      lookingFor: "Open data",
    });
    const sent = toRequest(addDrafts(values, lists));

    expect(sent.filters.excluded_technologies).toEqual(["Fakeware", "Sample tool"]);
    expect(sent.filters.accepted_languages).toEqual(["de"]);
  });

  it("keeps an unknown name in its box and stops the save", () => {
    const values = filled({ countries: { values: [], draft: "Narnia" } });
    const checked = addDrafts(values, lists);
    expect(checked.countries.draft).toBe("Narnia");
    expect(checkProfile(checked).map((p) => p.message)).toContain("unknownName");
  });

  it("drops repeated values, which a box shows once", () => {
    expect(
      toFormValues(
        profileOf({ filters: { ...profileOf().filters, accepted_languages: ["en", "en"] } }),
      ).acceptedLanguages.values,
    ).toEqual(["en"]);
  });
});
