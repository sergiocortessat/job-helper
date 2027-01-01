/** A box of values: what was added, and what is typed and not added yet. */
export type Box = { values: string[]; draft: string };

export type FormJobTitle = { title: string; synonyms: Box };

export type ProfileFormValues = {
  name: string;
  resumeId: string;
  workCountry: string;
  jobTitles: FormJobTitle[];
  acceptedLanguages: Box;
  excludedTitleWords: Box;
  excludedDescriptionWords: Box;
  excludedTechnologies: Box;
  excludedSeniority: Box;
  excludedCompanies: Box;
  excludedSectors: Box;
  excludedContractTypes: Box;
  countries: Box;
  worldwide: boolean;
  regions: string[];
  workplace: string[];
  maxOfferAgeDays: string;
  lookingFor: string;
};
