"use client";

import { useTranslations } from "next-intl";
import { placesOf } from "../utils/places";

/** The places of an offer, or of one of its links, in words. `null` with no place. */
export function usePlacesText(countryName: (code: string) => string) {
  const t = useTranslations("JobsPage");

  return (offer: Parameters<typeof placesOf>[0]): string | null => {
    const places = placesOf(offer, countryName, (code) => t(`regions.${code as "europe"}`));
    if (!places) return null;
    if (places.kind === "anywhere") return t("places.anywhere");
    if (places.kind === "named") return places.names.join(", ");
    const key = places.word === "countries" ? "places.moreCountries" : "places.morePlaces";
    return t(key, { place: places.first, count: places.count });
  };
}
