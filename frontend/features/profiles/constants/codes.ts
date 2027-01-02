// The codes that the API takes. A test compares them with the backend's.

export { COUNTRIES } from "@/lib/countries";

/** ISO 639-1. */
export const LANGUAGES = [
  "ar",
  "ca",
  "de",
  "en",
  "es",
  "eu",
  "fr",
  "gl",
  "it",
  "ja",
  "nl",
  "pl",
  "pt",
  "ru",
  "sv",
  "zh",
] as const;

/** In the order of the form. */
export const REGIONS = [
  "europe",
  "africa",
  "asia",
  "middle_east",
  "north_america",
  "latin_america",
  "oceania",
] as const;

export const WORKPLACES = ["remote", "hybrid", "on_site"] as const;
