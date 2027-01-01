import type { useTranslations } from "next-intl";
import type { SearchProfileResponse } from "@/lib/api/generated/types.gen";
import { REGIONS, WORKPLACES } from "../constants/codes";

/** The texts of "ProfileTitle". */
type Texts = ReturnType<typeof useTranslations>;

function titles([first = "", second = "", ...others]: string[], t: Texts): string {
  // With three or more, only the first is named.
  if (others.length > 0) return t("titles.more", { first, count: others.length + 1 });
  return second ? t("titles.two", { first, second }) : t("titles.one", { first });
}

/** The chosen workplaces, such as "remote or hybrid", or an empty text with none. */
export function workplaces(chosen: string[], t: Texts): string {
  const [first, second, third] = WORKPLACES.filter((code) => chosen.includes(code)).map((code) =>
    t(`workplace.${code}`),
  );
  if (third) return t("workplaces.three", { first, second, third });
  if (second) return t("workplaces.two", { first, second });
  return first ? t("workplaces.one", { first }) : "";
}

function places(names: string[], t: Texts): string {
  const [first = "", second = "", third = ""] = names;
  if (names.length > 3) return t("places.more", { first, second, count: names.length - 2 });
  if (names.length === 3) return t("places.three", { first, second, third });
  return second ? t("places.two", { first, second }) : t("places.one", { first });
}

/**
 * The title of a saved profile: its job titles, workplaces and places. Regions come first, in the
 * order of the form, then the countries by name.
 */
export function titleSentence(
  profile: SearchProfileResponse,
  t: Texts,
  countryName: (code: string) => string,
  locale: string,
): string {
  const { worldwide, regions, countries } = profile.search_areas;
  const collator = new Intl.Collator(locale);
  const names = [
    ...REGIONS.filter((code) => regions.includes(code)).map((code) => t(`regions.${code}`)),
    // Ordered by their plain name. Only then some get the article a sentence needs.
    ...[...countries]
      .sort((a, b) => collator.compare(countryName(a), countryName(b)))
      .map((code) => (t.has(`countries.${code}`) ? t(`countries.${code}`) : countryName(code))),
  ];
  const texts = {
    titles: titles(
      profile.job_titles.map((job) => job.title),
      t,
    ),
    workplaces: workplaces(profile.filters.workplace, t),
    places: worldwide ? t("places.worldwide") : places(names, t),
  };

  return texts.workplaces ? t("sentence", texts) : t("sentenceNoWorkplace", texts);
}
