/** What a row says about where the offer is open, before it is put in words. */
export type Places =
  | { kind: "anywhere" }
  | { kind: "named"; names: string[] }
  | { kind: "more"; first: string; count: number; word: "countries" | "places" };

type Offer = { worldwide: boolean; countries: string[]; regions: string[] };

/** Up to this many are named. */
const NAMED = 3;

/** The countries, in the order of the API, and then the regions. `null` with no place. */
export function placesOf(
  offer: Offer,
  countryName: (code: string) => string,
  regionName: (code: string) => string,
): Places | null {
  if (offer.worldwide) return { kind: "anywhere" };
  const names = [...offer.countries.map(countryName), ...offer.regions.map(regionName)];
  if (names.length === 0) return null;
  if (names.length <= NAMED) return { kind: "named", names };
  const word = offer.regions.length > 0 ? "places" : "countries";
  return { kind: "more", first: names[0], count: names.length - 1, word };
}
