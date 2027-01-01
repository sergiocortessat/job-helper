import type { ReviseSearchProfileRequest } from "@/lib/api/generated/types.gen";
import { plainName } from "@/lib/match-names";
import { addValues, splitValues } from "@/lib/tag-values";
import type { Box, ProfileFormValues } from "../types/profile-form";

type Options = readonly { value: string; label: string }[];

/** The names of the two boxes with a fixed list, to read what is typed in them. */
export type Lists = { languages: Options; countries: Options; locale: string };

/** Adds the typed text of a box of free values. A company's name may hold a comma. */
function addTyped(box: Box, commaSeparates = true): Box {
  return {
    values: addValues(box.values, splitValues(box.draft, commaSeparates)).values,
    draft: "",
  };
}

/** Adds the typed text of a box with a fixed list when it is one of its names, or leaves it. */
export function addName(box: Box, options: Options, locale: string): Box {
  const typed = plainName(box.draft, locale);
  const found = options.find((option) => plainName(option.label, locale) === typed);
  if (!typed || !found) return box;
  return { values: addValues(box.values, [found.value]).values, draft: "" };
}

/** The values with what is typed in each box added, as leaving the box does. */
export function addDrafts(values: ProfileFormValues, lists: Lists): ProfileFormValues {
  const countries = addName(values.countries, lists.countries, lists.locale);
  return {
    ...values,
    jobTitles: values.jobTitles.map((job) => ({ ...job, synonyms: addTyped(job.synonyms) })),
    acceptedLanguages: addName(values.acceptedLanguages, lists.languages, lists.locale),
    countries,
    // Adding a country leaves the whole world.
    worldwide: values.worldwide && countries.values.length === 0,
    excludedTitleWords: addTyped(values.excludedTitleWords),
    excludedDescriptionWords: addTyped(values.excludedDescriptionWords),
    excludedTechnologies: addTyped(values.excludedTechnologies),
    excludedSeniority: addTyped(values.excludedSeniority),
    excludedCompanies: addTyped(values.excludedCompanies, false),
    excludedSectors: addTyped(values.excludedSectors),
    excludedContractTypes: addTyped(values.excludedContractTypes),
  };
}

/** The profile as the API takes it, from values that `addDrafts` returned and that were checked. */
export function toRequest(values: ProfileFormValues): Omit<ReviseSearchProfileRequest, "version"> {
  const days = values.maxOfferAgeDays.trim();
  return {
    name: values.name,
    resume_id: values.resumeId,
    work_country: values.workCountry || null,
    job_titles: values.jobTitles.map(({ title, synonyms }) => ({
      title,
      synonyms: synonyms.values,
    })),
    filters: {
      excluded_title_words: values.excludedTitleWords.values,
      excluded_description_words: values.excludedDescriptionWords.values,
      excluded_technologies: values.excludedTechnologies.values,
      excluded_seniority: values.excludedSeniority.values,
      excluded_companies: values.excludedCompanies.values,
      excluded_sectors: values.excludedSectors.values,
      excluded_contract_types: values.excludedContractTypes.values,
      accepted_languages: values.acceptedLanguages.values,
      workplace: values.workplace,
      max_offer_age_days: days ? Number(days) : null,
    },
    search_areas: {
      worldwide: values.worldwide,
      regions: values.regions,
      countries: values.countries.values,
    },
    looking_for: values.lookingFor,
  };
}
