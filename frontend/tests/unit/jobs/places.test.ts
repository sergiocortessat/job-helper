import { describe, expect, it } from "vitest";
import { placesOf } from "../../../features/jobs/utils/places";

const countryName = (code: string) => `Country ${code}`;
const regionName = (code: string) => `Region ${code}`;
const offer = (overrides: Partial<Parameters<typeof placesOf>[0]> = {}) => ({
  worldwide: false,
  countries: [] as string[],
  regions: [] as string[],
  ...overrides,
});

describe("the places of an offer", () => {
  it("has no place without countries, regions or the whole world", () => {
    expect(placesOf(offer(), countryName, regionName)).toBeNull();
  });

  it("reads the whole world as anywhere, whatever else it names", () => {
    expect(
      placesOf(offer({ worldwide: true, countries: ["PL"] }), countryName, regionName),
    ).toEqual({ kind: "anywhere" });
  });

  it("names up to three countries in the order of the API", () => {
    expect(placesOf(offer({ countries: ["PL", "DE", "ES"] }), countryName, regionName)).toEqual({
      kind: "named",
      names: ["Country PL", "Country DE", "Country ES"],
    });
  });

  it("names regions after the countries, in one list of three", () => {
    expect(
      placesOf(offer({ countries: ["PL", "DE"], regions: ["europe"] }), countryName, regionName),
    ).toEqual({ kind: "named", names: ["Country PL", "Country DE", "Region europe"] });
  });

  it("with four or more countries, names the first and counts the others as countries", () => {
    expect(
      placesOf(offer({ countries: ["PL", "DE", "ES", "FR", "IT"] }), countryName, regionName),
    ).toEqual({ kind: "more", first: "Country PL", count: 4, word: "countries" });
  });

  it("with four or more places and a region among them, counts them as places", () => {
    expect(
      placesOf(
        offer({ countries: ["PL", "DE"], regions: ["europe", "asia"] }),
        countryName,
        regionName,
      ),
    ).toEqual({ kind: "more", first: "Country PL", count: 3, word: "places" });
  });

  it("keeps the region names from the region lookup, not the codes", () => {
    const places = placesOf(offer({ regions: ["europe"] }), countryName, regionName);
    expect(places).toEqual({ kind: "named", names: ["Region europe"] });
  });
});
