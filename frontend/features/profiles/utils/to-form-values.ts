import type { SearchProfileResponse } from "@/lib/api/generated/types.gen";
import { REGIONS, WORKPLACES } from "../constants/codes";
import type { Box, ProfileFormValues } from "../types/profile-form";

// A repeated value changes nothing in a search, and a box shows each value once.
const box = (values: string[] = []): Box => ({ values: [...new Set(values)], draft: "" });

/** The chosen codes in the order of the form, so ticking one back is not a change. */
const inOrder = (all: readonly string[], chosen: string[]) =>
  all.filter((code) => chosen.includes(code));

/** What the form starts with: a saved profile, or a new one. */
export function toFormValues(profile?: SearchProfileResponse): ProfileFormValues {
  const filters = profile?.filters;
  const areas = profile?.search_areas;
  const jobTitles = profile
    ? profile.job_titles.map(({ title, synonyms }) => ({ title, synonyms: box(synonyms) }))
    : [{ title: "", synonyms: box() }];

  return {
    name: profile?.name ?? "",
    resumeId: profile?.resume_id ?? "",
    workCountry: profile?.work_country ?? "",
    jobTitles,
    acceptedLanguages: box(filters?.accepted_languages),
    excludedTitleWords: box(filters?.excluded_title_words),
    excludedDescriptionWords: box(filters?.excluded_description_words),
    excludedTechnologies: box(filters?.excluded_technologies),
    excludedSeniority: box(filters?.excluded_seniority),
    excludedCompanies: box(filters?.excluded_companies),
    excludedSectors: box(filters?.excluded_sectors),
    excludedContractTypes: box(filters?.excluded_contract_types),
    countries: box(areas?.countries),
    worldwide: areas?.worldwide ?? false,
    // A new profile starts with Europe.
    regions: areas ? inOrder(REGIONS, areas.regions) : ["europe"],
    workplace: inOrder(WORKPLACES, filters?.workplace ?? []),
    maxOfferAgeDays: filters?.max_offer_age_days?.toString() ?? "",
    lookingFor: profile?.looking_for ?? "",
  };
}
