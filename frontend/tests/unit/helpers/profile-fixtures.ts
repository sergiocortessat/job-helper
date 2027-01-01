// Fictional profile data for the tests of the profile screens. No real person or company is named here.
import type {
  SearchProfileResponse,
  SearchProfileSummaryResponse,
} from "@/lib/api/generated/types.gen";

/** A saved profile with every field filled in. `patch` replaces whole fields. */
export function profileOf(patch: Partial<SearchProfileResponse> = {}): SearchProfileResponse {
  return {
    id: "profile-1",
    name: "Sample profile",
    version: 1,
    created_at: "2026-12-29T10:00:00Z",
    updated_at: "2026-12-30T12:00:00Z",
    resume_id: "resume-1",
    work_country: "ES",
    job_titles: [{ title: "Data analyst", synonyms: ["Analyst"] }],
    filters: {
      excluded_title_words: ["intern"],
      excluded_description_words: ["on call"],
      excluded_technologies: ["Fakeware"],
      excluded_seniority: ["junior"],
      excluded_companies: ["Example Corp, Ltd"],
      excluded_sectors: ["Sample sector"],
      excluded_contract_types: ["temporary"],
      accepted_languages: ["en", "es"],
      workplace: ["remote", "hybrid"],
      max_offer_age_days: 14,
    },
    search_areas: { worldwide: false, regions: ["europe"], countries: ["NL"] },
    looking_for: "Analysis of open data.",
    ...patch,
  };
}

/** The line of a profile in the header: its id and name. */
export function summaryOf(profile: SearchProfileResponse): SearchProfileSummaryResponse {
  return {
    id: profile.id,
    name: profile.name,
    version: profile.version,
    updated_at: profile.updated_at,
    resume_id: profile.resume_id,
  };
}
