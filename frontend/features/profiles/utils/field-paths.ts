import type { ProfileFormValues } from "../types/profile-form";

/** The boxes inside "More filters". */
export const MORE_FILTERS = [
  "excludedDescriptionWords",
  "excludedSeniority",
  "excludedSectors",
  "excludedContractTypes",
] as const;

/** The boxes of "Skip offers with" that are always on screen. */
export const SKIP_FILTERS = [
  "excludedTitleWords",
  "excludedTechnologies",
  "excludedCompanies",
] as const;

const PARTS: Record<string, readonly string[]> = {
  basics: ["name", "resumeId", "workCountry", "acceptedLanguages"],
  where: ["regions", "countries", "workplace"],
  want: ["lookingFor"],
  skip: [...SKIP_FILTERS, "maxOfferAgeDays", ...MORE_FILTERS],
};

/** What has to be open before a field can be seen: its part, and "More filters" if inside. */
export function partsOf(path: string): string[] {
  const part = Object.keys(PARTS).find((name) => PARTS[name].includes(path)) ?? "titles";
  return (MORE_FILTERS as readonly string[]).includes(path) ? [part, "more"] : [part];
}

/** Every field that can be wrong, in the order on screen: two columns on desktop. */
export function fieldPaths(values: ProfileFormValues, desktop: boolean): string[] {
  const titles = [
    ...values.jobTitles.flatMap((_, i) => [`jobTitles.${i}.title`, `jobTitles.${i}.synonyms`]),
    "jobTitles",
  ];
  const { basics, where, want, skip } = PARTS;

  return desktop
    ? [...basics, ...where, ...want, ...titles, ...skip]
    : [...basics, ...titles, ...where, ...skip, ...want];
}
