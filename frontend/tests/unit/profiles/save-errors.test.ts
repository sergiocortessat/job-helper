import { describe, expect, it } from "vitest";
import type { ProfileFormValues } from "@/features/profiles/types/profile-form";
import { saveProblem } from "@/features/profiles/utils/save-problem";
import { toFormValues } from "@/features/profiles/utils/to-form-values";
import { apiError } from "../helpers/resume-fixtures";

const values = (patch: Partial<ProfileFormValues> = {}): ProfileFormValues => ({
  ...toFormValues(),
  name: "Sample profile",
  resumeId: "resume-1",
  jobTitles: [{ title: "Data analyst", synonyms: { values: [], draft: "" } }],
  ...patch,
});

/** The fields that one rejected field of the API is shown at. */
const rejected = (field: string | null, form = values()) =>
  saveProblem(apiError("INVALID_SEARCH_PROFILE", [{ field, message: "bad" }]), form).fields;

describe("each field of the API is shown at its field of the form", () => {
  it.each([
    ["body.name", "name"],
    ["body.resume_id", "resumeId"],
    ["body.work_country", "workCountry"],
    ["body.job_titles", "jobTitles"],
    ["body.looking_for", "lookingFor"],
    ["body.filters.excluded_title_words", "excludedTitleWords"],
    ["body.filters.excluded_description_words", "excludedDescriptionWords"],
    ["body.filters.excluded_technologies", "excludedTechnologies"],
    ["body.filters.excluded_seniority", "excludedSeniority"],
    ["body.filters.excluded_companies", "excludedCompanies"],
    ["body.filters.excluded_sectors", "excludedSectors"],
    ["body.filters.excluded_contract_types", "excludedContractTypes"],
    ["body.filters.accepted_languages", "acceptedLanguages"],
    ["body.filters.accepted_languages.1", "acceptedLanguages"],
    ["body.filters.workplace", "workplace"],
    ["body.filters.workplace.0", "workplace"],
    ["body.filters.max_offer_age_days", "maxOfferAgeDays"],
    ["body.search_areas", "regions"],
    ["body.search_areas.worldwide", "regions"],
    ["body.search_areas.regions", "regions"],
    ["body.search_areas.regions.0", "regions"],
    ["body.search_areas.countries", "countries"],
    ["body.search_areas.countries.2", "countries"],
  ])("%s is shown at %s", (field, path) => {
    expect(rejected(field).map((f) => f.path)).toEqual([path]);
  });

  it.each([
    ["body.job_titles.0.title", "jobTitles.0.title"],
    ["body.job_titles.2.synonyms", "jobTitles.2.synonyms"],
    ["body.job_titles.1.synonyms.3", "jobTitles.1.synonyms"],
  ])("%s is shown at the job title %s", (field, path) => {
    expect(rejected(field).map((f) => f.path)).toEqual([path]);
  });
});

describe("what is not a field of the form", () => {
  it.each(["version", "body", "id", "body.unknown_field", null])(
    "%s is reported as something else",
    (field) => {
      const problem = saveProblem(
        apiError("INVALID_SEARCH_PROFILE", [{ field, message: "x" }]),
        values(),
      );
      expect(problem.fields).toEqual([]);
      expect(problem.problem).toEqual({ kind: "fields", other: true });
    },
  );

  it("shows the message of the API to nobody", () => {
    const problem = saveProblem(
      apiError("INVALID_SEARCH_PROFILE", [{ field: "body.name", message: "SECRET-TEXT" }]),
      values({ name: "a".repeat(101) }),
    );
    expect(JSON.stringify(problem)).not.toContain("SECRET-TEXT");
  });
});

describe("the text of each rejected field", () => {
  it("says the name is empty, too long, or a name that cannot be saved", () => {
    expect(rejected("body.name", values({ name: "  " }))[0].message).toBe("nameEmpty");
    expect(rejected("body.name", values({ name: "a".repeat(101) }))[0].message).toBe("nameLong");
    expect(rejected("body.name", values({ name: "Fine" }))[0].message).toBe("cannotSave");
  });

  it("says a taken name whatever the field sent", () => {
    const problem = saveProblem(apiError("SEARCH_PROFILE_NAME_TAKEN"), values());
    expect(problem.fields).toEqual([{ path: "name", message: "nameTaken" }]);
    expect(problem.problem).toEqual({ kind: "fields", other: false });
  });

  it("says to choose a CV when none is chosen, and that it is gone otherwise", () => {
    expect(rejected("body.resume_id", values({ resumeId: "" }))[0].message).toBe("cvEmpty");
    expect(rejected("body.resume_id", values({ resumeId: "resume-9" }))[0].message).toBe("cvGone");
  });

  it("says a title is empty when the one sent is blank", () => {
    const blank = values({ jobTitles: [{ title: " ", synonyms: { values: [], draft: "" } }] });
    expect(rejected("body.job_titles.0.title", blank)[0].message).toBe("titleEmpty");
  });

  it("says no title when the list is empty", () => {
    expect(rejected("body.job_titles", values({ jobTitles: [] }))[0].message).toBe("noTitle");
  });

  it("says the age is wrong", () => {
    expect(rejected("body.filters.max_offer_age_days")[0].message).toBe("days");
  });

  it("says no area when none is chosen", () => {
    expect(
      rejected("body.search_areas", values({ regions: [], worldwide: false }))[0].message,
    ).toBe("noArea");
  });
});

describe("the conflict, the missing profile and the lost connection", () => {
  it("says the profile changed", () => {
    expect(saveProblem(apiError("SEARCH_PROFILE_CHANGED"), values()).problem).toEqual({
      kind: "changed",
      loadFailed: false,
    });
  });

  it("says the profile no longer exists", () => {
    expect(saveProblem(apiError("SEARCH_PROFILE_NOT_FOUND"), values()).problem).toEqual({
      kind: "gone",
    });
  });

  it("says the API does not answer when no answer arrives", () => {
    expect(saveProblem(new TypeError("Failed to fetch"), values()).problem).toEqual({
      kind: "noAnswer",
    });
  });

  it("says the database does not answer", () => {
    expect(saveProblem(apiError("DATABASE_UNAVAILABLE"), values()).problem).toEqual({
      kind: "databaseDown",
    });
  });
});
