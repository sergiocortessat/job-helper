import { describe, expect, it } from "vitest";
import type { Row } from "../../../features/jobs/types/offers";
import { namedCountries, rowsOfCountry, rowsOfTab } from "../../../features/jobs/utils/filters";

function ad(id: string, overrides: Partial<Row> = {}): Row {
  return {
    id,
    title: `Offer ${id}`,
    company: null,
    worldwide: false,
    regions: [],
    countries: [],
    open_countries: [],
    workplace: null,
    status: "new",
    posted_on: null,
    added_at: "2026-12-01T10:00:00Z",
    status_changed_at: "2026-12-01T10:00:00Z",
    notices: [],
    closed: false,
    group: null,
    ...overrides,
  } as unknown as Row;
}

describe("the tabs and the status filter", () => {
  const rows = [ad("a", { status: "saved" }), ad("b", { status: "applied" }), ad("c")];

  it("shows the rows of the tab", () => {
    expect(rowsOfTab(rows, "saved", null).map((row) => row.id)).toEqual(["a"]);
  });

  it("shows every row in All, or only the rows of the chosen status", () => {
    expect(rowsOfTab(rows, "all", null)).toHaveLength(3);
    expect(rowsOfTab(rows, "all", "applied").map((row) => row.id)).toEqual(["b"]);
  });
});

describe("the country filter", () => {
  const named = ad("named", { countries: ["PL"], open_countries: ["PL"] });
  const region = ad("region", { regions: ["europe"], open_countries: ["DE", "PL"] });
  const worldwide = ad("world", { worldwide: true });
  const other = ad("other", { countries: ["ES"], open_countries: ["ES"] });
  const rows = [named, region, worldwide, other];

  it("keeps the offers for the country, for a region that has it, and for anywhere", () => {
    expect(rowsOfCountry(rows, "PL").map((row) => row.id)).toEqual(["named", "region", "world"]);
  });

  it("keeps a group when one of its ads is open to the country, with the whole group row", () => {
    const group = ad("group", {
      group: { ads: [ad("x", { open_countries: ["ES"] }), ad("y", { open_countries: ["DE"] })] },
    } as unknown as Partial<Row>);

    expect(rowsOfCountry([group], "DE")).toEqual([group]);
    expect(rowsOfCountry([group], "PL")).toEqual([]);
  });

  it("shows every row when no country is chosen", () => {
    expect(rowsOfCountry(rows, null)).toHaveLength(4);
  });

  it("offers each named country once", () => {
    expect(namedCountries([named, other, ad("again", { countries: ["PL"] })])).toEqual([
      "PL",
      "ES",
    ]);
  });
});
