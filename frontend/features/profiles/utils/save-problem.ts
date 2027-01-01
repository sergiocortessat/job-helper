import {
  type DeleteProblem,
  type Refusal,
  readDeleteProblem,
  readRefusal,
} from "@/lib/save-problem";
import type { ProfileFormValues } from "../types/profile-form";
import { isTooLong } from "./form-schema";

const CODES = {
  changed: "SEARCH_PROFILE_CHANGED",
  notFound: "SEARCH_PROFILE_NOT_FOUND",
  nameTaken: "SEARCH_PROFILE_NAME_TAKEN",
  rejected: ["INVALID_SEARCH_PROFILE", "INVALID_REQUEST"],
};

/** The box of the form for each field of the API that holds a list or one value. */
const PATHS: Record<string, string> = {
  name: "name",
  resume_id: "resumeId",
  work_country: "workCountry",
  job_titles: "jobTitles",
  looking_for: "lookingFor",
  "filters.excluded_title_words": "excludedTitleWords",
  "filters.excluded_description_words": "excludedDescriptionWords",
  "filters.excluded_technologies": "excludedTechnologies",
  "filters.excluded_seniority": "excludedSeniority",
  "filters.excluded_companies": "excludedCompanies",
  "filters.excluded_sectors": "excludedSectors",
  "filters.excluded_contract_types": "excludedContractTypes",
  "filters.accepted_languages": "acceptedLanguages",
  "filters.workplace": "workplace",
  "filters.max_offer_age_days": "maxOfferAgeDays",
  search_areas: "regions",
  "search_areas.worldwide": "regions",
  "search_areas.regions": "regions",
  "search_areas.countries": "countries",
};

/** The field of the form that a field of the API's error stands for, if there is one. */
function formPath(field: string): string | null {
  const path = field.replace(/^body\./, "");

  const job = /^job_titles\.(\d+)\.(title|synonyms)(\.\d+)?$/.exec(path);
  if (job) return `jobTitles.${job[1]}.${job[2]}`;

  // A position in a list, such as `filters.workplace.0`, belongs to the box of the list.
  return PATHS[path.replace(/\.\d+$/, "")] ?? null;
}

/** The text for a rejected value: chosen by the field and by what was sent. */
function messageFor(path: string, values: ProfileFormValues): string {
  if (path === "name") {
    if (values.name.trim() === "") return "nameEmpty";
    return isTooLong(values.name) ? "nameLong" : "cannotSave";
  }
  if (path === "resumeId") return values.resumeId ? "cvGone" : "cvEmpty";
  if (path === "jobTitles") return "noTitle";
  if (path === "maxOfferAgeDays") return "days";
  if (path === "regions") {
    const none = !values.worldwide && !values.regions.length && !values.countries.values.length;
    return none ? "noArea" : "cannotSave";
  }
  const title = /^jobTitles\.(\d+)\.title$/.exec(path);
  if (title && !values.jobTitles[Number(title[1])]?.title.trim()) return "titleEmpty";
  return "cannotSave";
}

/** Why the API did not save, and the fields it rejected. `values` are what was sent. */
export function saveProblem(error: unknown, values: ProfileFormValues): Refusal {
  return readRefusal(error, CODES, (field) => {
    const path = formPath(field);
    return path ? { path, message: messageFor(path, values) } : null;
  });
}

/** Why the API did not delete. */
export function deleteProblem(error: unknown): DeleteProblem {
  return readDeleteProblem(error, CODES);
}
